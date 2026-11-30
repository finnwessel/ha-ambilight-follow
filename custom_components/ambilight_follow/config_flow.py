"""Config flow: one entry per leader light, one sub-entry per lamp that can follow."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryFlow,
    SubentryFlowResult,
)
from homeassistant.const import CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
)

from .const import CONF_ENTITY, DOMAIN, SUBENTRY_LIGHT

_LIGHT = EntitySelector(EntitySelectorConfig(domain="light"))


class AmbilightConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(title=user_input[CONF_NAME], data={})
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_NAME, default="Ambilight"): str}),
        )

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls, config_entry: ConfigEntry
    ) -> dict[str, type[ConfigSubentryFlow]]:
        return {SUBENTRY_LIGHT: LightSubentryFlow}


class _SubentryFlow(ConfigSubentryFlow):
    def _schema(self, defaults: dict[str, Any]) -> vol.Schema:
        raise NotImplementedError

    def _data(self, user_input: dict[str, Any]) -> dict[str, Any]:
        return {k: v for k, v in user_input.items() if k != CONF_NAME}

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        if user_input is not None:
            return self.async_create_entry(title=user_input[CONF_NAME], data=self._data(user_input))
        return self.async_show_form(step_id="user", data_schema=self._schema({}))

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        sub = self._get_reconfigure_subentry()
        if user_input is not None:
            return self.async_update_and_abort(
                self._get_entry(), sub, title=user_input[CONF_NAME], data=self._data(user_input)
            )
        return self.async_show_form(
            step_id="reconfigure", data_schema=self._schema({CONF_NAME: sub.title, **sub.data})
        )


class LightSubentryFlow(_SubentryFlow):
    """A normal lamp: it simply gets the leader's commands."""

    def _schema(self, d: dict[str, Any]) -> vol.Schema:
        return vol.Schema(
            {
                vol.Required(CONF_NAME, default=d.get(CONF_NAME, vol.UNDEFINED)): str,
                vol.Required(CONF_ENTITY, default=d.get(CONF_ENTITY, vol.UNDEFINED)): _LIGHT,
            }
        )
