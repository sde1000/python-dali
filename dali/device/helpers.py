"""
Helper functions and classes, used in various other places through the library
"""
from __future__ import annotations

import warnings
from typing import Iterable, Optional

from dali import address
from dali.command import DITM
from dali.sequences import DALISequence
from dali.device.sequences import AutodiscoverDITM


# This is just a dict. Its use is deprecated; just use a plain dict
# instead! Use dali.device.sequences.AutodiscoverDITM if you need to
# construct one from the bus.

class DeviceInstanceTypeMapper(
        dict[tuple[address.DeviceShort, address.InstanceNumber],
             address.InstanceType]):
    """DeviceInstanceTypeMapper

    Part 103 defines five different event message addressing schemes, as per
    Table 8 of IEC 62386.103. These are: "Instance", "Device",
    "Device/Instance", "Device Group" and "Instance Group". Four of these
    only rely on data contained within the message itself, however the
    "Device/Instance" addressing scheme does not include information in the
    24 bits of the message to indicate the instance type - which means that
    without further knowledge it is not possible to decode these messages.

    DeviceInstanceTypeMapper stores a mapping from the address and instance
    number of a device to the instance type, thus allowing a higher-level
    system to decode "Device/Instance" messages.

    Use of this class is deprecated; it's just a dict! Use a dict of
    type dali.command.DITM instead.
    """
    @property
    def mapping(self) -> DITM:
        return self

    def autodiscover(
        self,
        addresses: int | tuple[int, int] | Iterable[int] = (0, 63),
        quiescent_settle: float = 0.2,
        status_attempts: int = 3,
    ) -> DALISequence:
        """Update this DeviceInstanceTypeMapper from the bus
        """

        ditm = yield from AutodiscoverDITM(
            addresses, quiescent_settle, status_attempts)
        self.update(ditm)

    def add_type(
        self,
        *,
        short_address: address.DeviceShort,
        instance_number: address.InstanceNumber,
        instance_type: address.InstanceType,
    ) -> None:
        """
        Adds a mapping from device address and instance number to instance
        type, so that the "Device/Instance" addressing scheme can be used for
        event messages. Using this method will enable Device/Instance
        messages to be decoded properly, instead of returning the default
        `AmbiguousInstanceType` The * barrier means that arguments must be
        named, this is to avoid accidental ambiguity.

        :param short_address: Integer or `DeviceShort` of the relevant address
        :param instance_number: Integer or `InstanceNumber` of the relevant
        instance number
        :param instance_type: Either an integer corresponding to the instance
        type, e.g. 1 for "Part 301", or the module name that implements the type
         e.g. "device.pushbutton" (which internally has a property
         `instance_type`)
        :return: None
        """
        if isinstance(short_address, address.DeviceShort):
            _short_address = short_address
        else:
            warnings.warn(
                "Passing int for short_address to DeviceInstanceTypeMapper "
                "is not longer supported; pass a DeviceShort instead",
                DeprecationWarning, stacklevel=2)
            _short_address = address.DeviceShort(short_address)
        if isinstance(instance_number, address.InstanceNumber):
            _instance_number = instance_number
        else:
            warnings.warn(
                "Passing int for instance_number to DeviceInstanceTypeMapper "
                "is no longer supported; pass an InstanceNumber instead",
                DeprecationWarning, stacklevel=2)
            _instance_number = address.InstanceNumber(instance_number)
        if hasattr(instance_type, "instance_type"):
            instance_type = address.InstanceType(
                int(instance_type.instance_type))
        self[(_short_address, _instance_number)] = instance_type

    def get_type(
        self,
        *,
        short_address: address.DeviceShort,
        instance_number: address.InstanceNumber,
    ) -> Optional[address.InstanceType]:
        """
        Looks up the instance type based on the short address and instance
        number. Only works if this has previously been added through a call
        to `add_type()`. The * barrier means that arguments must be named,
        this is to avoid accidental ambiguity.

        :param short_address: Integer or `DeviceShort` of the relevant address
        :param instance_number: Integer or `InstanceNumber` of the relevant
        instance number
        :return: Either the instance type as an integer, or None
        """
        if isinstance(short_address, address.DeviceShort):
            _short_address = short_address
        else:
            warnings.warn(
                "Passing int for short_address to DeviceInstanceTypeMapper "
                "is no longer supported; pass a DeviceShort instead",
                DeprecationWarning, stacklevel=2)
            _short_address = address.DeviceShort(short_address)
        if isinstance(instance_number, address.InstanceNumber):
            _instance_number = instance_number
        else:
            warnings.warn(
                "Passing int for instance_number to DeviceInstanceTypeMapper "
                "is no longer supported; pass an InstanceNumber instead",
                DeprecationWarning, stacklevel=2)
            _instance_number = address.InstanceNumber(instance_number)
        return self.get(
            (_short_address, _instance_number), None)
