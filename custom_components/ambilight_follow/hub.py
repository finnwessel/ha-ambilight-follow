"""The hub: passes the leader's commands to the lamps that follow and derives its state."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from dataclasses import dataclass
from statistics import mean

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo

from .const import CONF_ENTITY, DOMAIN

_LOGGER = logging.getLogger(__name__)

# Colour temperature range of the leader when no lamp reports one, and the
# bounds a lamp's report is clamped to (some report nonsense such as 15 K).
MIN_KELVIN = 1000
MAX_KELVIN = 10000


@dataclass(frozen=True, slots=True)
class Command:
    """What the leader was told to do."""

    power: bool
    brightness: int | None = None
    hs: tuple[float, float] | None = None
    kelvin: int | None = None
    transition: float | None = None


@dataclass(frozen=True, slots=True)
class LeaderState:
    on: bool
    brightness: int | None = None
    hs: tuple[float, float] | None = None
    kelvin: int | None = None


@dataclass(frozen=True, slots=True)
class Follower:
    subentry_id: str
    name: str
    entity: str


def device_info(hub: AmbilightHub) -> DeviceInfo:
    return DeviceInfo(
        identifiers={(DOMAIN, hub.entry.entry_id)},
        name=hub.entry.title,
        manufacturer="Ambilight Follow",
    )


class AmbilightHub:
    """One leader light and the lamps that follow it."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.followers = {
            sid: Follower(sid, sub.title, sub.data[CONF_ENTITY])
            for sid, sub in entry.subentries.items()
        }
        self._follow = dict.fromkeys(self.followers, True)
        self._listeners: list[CALLBACK_TYPE] = []
        self.device_id: str | None = None  # registry id of the main device, set at setup

    # ------------------------------------------------------------------ listeners / flags

    @callback
    def async_add_listener(self, update: CALLBACK_TYPE) -> Callable[[], None]:
        self._listeners.append(update)
        return lambda: self._listeners.remove(update)

    @callback
    def _notify(self) -> None:
        for update in list(self._listeners):
            update()

    def watched_entities(self) -> list[str]:
        return sorted({f.entity for f in self.followers.values()})

    def is_following(self, subentry_id: str) -> bool:
        return self._follow.get(subentry_id, True)

    def following(self, exclude: frozenset[str] | set[str] = frozenset()) -> list[Follower]:
        return [
            f
            for f in self.followers.values()
            if self._follow[f.subentry_id] and f.subentry_id not in exclude
        ]

    @callback
    def restore_follow(self, subentry_id: str, follow: bool) -> None:
        """Set a remembered value at start-up (no sync, no notification)."""
        self._follow[subentry_id] = follow

    async def async_set_follow(self, subentry_id: str, follow: bool, sync: bool = True) -> None:
        if self._follow.get(subentry_id) == follow:
            return
        snapshot = self._snapshot({subentry_id}) if follow and sync else None
        self._follow[subentry_id] = follow
        self._notify()
        if snapshot is not None:
            await self.async_command(snapshot, [self.followers[subentry_id]])

    async def async_follow_all(self, sync: bool = True) -> None:
        """All lamps follow the leader again and take over its current state."""
        newly = [f for f in self.followers.values() if not self._follow[f.subentry_id]]
        if not newly:
            return
        snapshot = self._snapshot({f.subentry_id for f in newly}) if sync else None
        for f in newly:
            self._follow[f.subentry_id] = True
        self._notify()
        if snapshot is not None:
            await self.async_command(snapshot, newly)

    # ------------------------------------------------------------------ state

    def _read(self, entity_id: str) -> LeaderState | None:
        state = self.hass.states.get(entity_id)
        if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return None
        if state.state != STATE_ON:
            return LeaderState(False)
        attrs = state.attributes
        hs = kelvin = None
        if attrs.get("color_mode") == "color_temp":
            kelvin = attrs.get("color_temp_kelvin")
        elif attrs.get("hs_color"):
            hs = tuple(attrs["hs_color"])
        return LeaderState(True, attrs.get("brightness"), hs, kelvin)

    def _members(self, exclude: frozenset[str] | set[str] = frozenset()) -> list[Follower]:
        """The lamps that follow, or all lamps if none does (like a light group)."""
        return self.following(exclude) or [
            f for f in self.followers.values() if f.subentry_id not in exclude
        ]

    def kelvin_range(self) -> tuple[int, int]:
        """Colour temperature range every following lamp can show.

        The largest minimum and the smallest maximum of the lamps that report
        one, so a slider on the leader never asks for a value some lamps cannot
        show. Without such lamps, or if their ranges do not overlap, the wide
        default range.
        """
        lows, highs = [], []
        for f in self._members():
            state = self.hass.states.get(f.entity)
            if state is None:
                continue
            low = state.attributes.get("min_color_temp_kelvin")
            high = state.attributes.get("max_color_temp_kelvin")
            if isinstance(low, (int, float)) and isinstance(high, (int, float)):
                lows.append(low)
                highs.append(high)
        if not lows:
            return MIN_KELVIN, MAX_KELVIN
        low = max(MIN_KELVIN, round(max(lows)))
        high = min(MAX_KELVIN, round(min(highs)))
        return (low, high) if low <= high else (MIN_KELVIN, MAX_KELVIN)

    def leader_state(self, exclude: frozenset[str] | set[str] = frozenset()) -> LeaderState | None:
        """The leader's state, derived from the lamps that follow (like a light group)."""
        members = self._members(exclude)
        states = [s for f in members if (s := self._read(f.entity)) is not None]
        if not states:
            return None
        on = [s for s in states if s.on]
        if not on:
            return LeaderState(False)
        brightness = [s.brightness for s in on if s.brightness is not None]
        kelvins = [s.kelvin for s in on if s.kelvin]
        hss = [s.hs for s in on if s.hs]
        return LeaderState(
            True,
            round(mean(brightness)) if brightness else None,
            hss[0] if hss else None,
            round(mean(kelvins)) if kelvins and not hss else None,
        )

    def _snapshot(self, exclude: set[str]) -> Command | None:
        state = self.leader_state(exclude)
        if state is None:
            return None
        if not state.on:
            return Command(False)
        return Command(True, state.brightness, state.hs, state.kelvin)

    # ------------------------------------------------------------------ commands

    async def async_command(self, command: Command, targets: list[Follower] | None = None) -> None:
        targets = self.following() if targets is None else targets
        await asyncio.gather(*(self._send(f, command) for f in targets))

    async def _send(self, follower: Follower, command: Command) -> None:
        data: dict = {"entity_id": follower.entity}
        if command.power:
            for key, value in (
                ("brightness", command.brightness),
                ("hs_color", list(command.hs) if command.hs else None),
                ("color_temp_kelvin", command.kelvin),
            ):
                if value is not None:
                    data[key] = value
        if command.transition is not None:
            data["transition"] = command.transition
        try:
            await self.hass.services.async_call(
                "light", "turn_on" if command.power else "turn_off", data, blocking=True
            )
        except HomeAssistantError as err:
            _LOGGER.warning("Could not set %s: %s", follower.entity, err)
