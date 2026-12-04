#!/usr/bin/env python3
# Copyright (C) 2026 Michael Kranz <michasHL> - License: GNU General Public License v2
"""Checkmk rulesets v1 definitions for openwrt_extended."""

from __future__ import annotations

from cmk.rulesets.v1 import Title
from cmk.rulesets.v1.form_specs import (
    BooleanChoice,
    DefaultValue,
    DictElement,
    Dictionary,
    Integer,
    LevelDirection,
    ServiceState,
    SimpleLevels,
)
from cmk.rulesets.v1.rule_specs import (
    CheckParameters,
    HostAndItemCondition,
    HostCondition,
    Topic,
)


def _form_openwrt_wifi() -> Dictionary:
    return Dictionary(
        elements={
            "clients_upper": DictElement(
                parameter_form=SimpleLevels(
                    title=Title("Upper levels on associated clients"),
                    level_direction=LevelDirection.UPPER,
                    form_spec_template=Integer(),
                    prefill_fixed_levels=DefaultValue((40, 60)),
                ),
                required=False,
            ),
            "clients_lower": DictElement(
                parameter_form=SimpleLevels(
                    title=Title("Lower levels on associated clients"),
                    level_direction=LevelDirection.LOWER,
                    form_spec_template=Integer(),
                    prefill_fixed_levels=DefaultValue((1, 0)),
                ),
                required=False,
            ),
        },
    )


rule_spec_openwrt_wifi = CheckParameters(
    name="openwrt_wifi",
    title=Title("OpenWrt Wi-Fi radio"),
    topic=Topic.NETWORKING,
    parameter_form=_form_openwrt_wifi,
    condition=HostAndItemCondition(item_title=Title("Wi-Fi interface")),
)


def _form_openwrt_ipset() -> Dictionary:
    return Dictionary(
        elements={
            "elements_lower": DictElement(
                parameter_form=SimpleLevels(
                    title=Title("Minimum number of nftables set elements"),
                    level_direction=LevelDirection.LOWER,
                    form_spec_template=Integer(),
                    prefill_fixed_levels=DefaultValue((10, 1)),
                ),
                required=False,
            ),
        },
    )


rule_spec_openwrt_ipset = CheckParameters(
    name="openwrt_ipset",
    title=Title("OpenWrt firewall4 nftables ipset"),
    topic=Topic.NETWORKING,
    parameter_form=_form_openwrt_ipset,
    condition=HostAndItemCondition(item_title=Title("ipset name")),
)


def _form_openwrt_firmware() -> Dictionary:
    return Dictionary(
        elements={
            "update_available_state": DictElement(
                parameter_form=ServiceState(
                    title=Title("State when a newer OpenWrt release is available"),
                    prefill=DefaultValue(ServiceState.WARN),
                ),
                required=False,
            ),
        },
    )


rule_spec_openwrt_firmware = CheckParameters(
    name="openwrt_firmware",
    title=Title("OpenWrt Firmware (owut)"),
    topic=Topic.OPERATING_SYSTEM,
    parameter_form=_form_openwrt_firmware,
    condition=HostCondition(),
)


def _form_openwrt_packages() -> Dictionary:
    return Dictionary(
        elements={
            "upgradable_levels": DictElement(
                parameter_form=SimpleLevels(
                    title=Title("Upgradable packages"),
                    level_direction=LevelDirection.UPPER,
                    form_spec_template=Integer(),
                    prefill_fixed_levels=DefaultValue((1, 50)),
                ),
                required=False,
            ),
            "suppress_when_firmware_outdated": DictElement(
                parameter_form=BooleanChoice(
                    title=Title(
                        "Suppress package alerts when a newer firmware release is available"
                    ),
                    prefill=DefaultValue(True),
                ),
                required=False,
            ),
        },
    )


rule_spec_openwrt_packages = CheckParameters(
    name="openwrt_packages",
    title=Title("OpenWrt Packages (apk/opkg)"),
    topic=Topic.OPERATING_SYSTEM,
    parameter_form=_form_openwrt_packages,
    condition=HostCondition(),
)
