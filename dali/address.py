"""Addressing

Addressing for control gear is described in IEC 62386-102 section 7.2.
Forward frames can be addressed to one of 64 short addresses, one of
16 group addresses, to all devices, or to all devices that do not have
a short address assigned.

Addressing for control devices is described in IEC 62386-103 section
7.2.1.2.  Command frames can be addressed to one of 64 short
addresses, one of 32 group addresses, to all devices, or to all
devices that do not have a short address assigned.

Addressing for control device instances is described in IEC 62386-103
section 7.2.1.3.  Command frames can be addressed to one of 32
instance numbers, one of 32 instance groups, one of 32 instance types,
or to all instances (broadcast).  For all those types of address,
command frames can also be addressed to features.

Addressing for event messages is described in IEC 62386-103 section
7.2.2.  Decoding of event messages is not implemented here; it is
implemented in dali.device.general.
"""

from __future__ import annotations

from typing import Optional
from abc import ABC, abstractmethod
from collections import defaultdict
from dali.frame import ForwardFrame
from dali.exceptions import IncompatibleFrame


_bad_frame_length = IncompatibleFrame("Unsupported frame size")


###############################################################################
# Address bytes
###############################################################################


class Address(ABC):
    """An address for one or more bus units."""

    __slots__ = ()
    supported_frame_sizes: set[int] = set()
    _addrtypes: dict[int, list[type[Address]]] = defaultdict(list)

    def __init_subclass__(cls) -> None:
        super().__init_subclass__()
        if hasattr(cls, "__abstractmethods__") and cls.__abstractmethods__:
            # Don't register abstract subclasses
            return None
        for fs in cls.supported_frame_sizes:
            cls._addrtypes[fs].append(cls)

    @classmethod
    def from_frame(cls, f: ForwardFrame) -> Optional[Address]:
        """Return an Address object

        If the frame has a destination address, return a suitable
        Address object; otherwise return None.
        """
        if cls != Address:
            return None
        for at in cls._addrtypes[len(f)]:
            r = at.from_frame(f)
            if r:
                return r
        return None

    @abstractmethod
    def add_to_frame(self, f: ForwardFrame) -> None:
        ...

    def __str__(self) -> str:
        return "<no address>"


class GearAddress(Address):
    """Base class for control gear addresses"""

    __slots__ = ()
    supported_frame_sizes = {16}


class DeviceAddress(Address):
    """Base class for control device addresses"""

    __slots__ = ()
    supported_frame_sizes = {24}


class GearBroadcast(GearAddress):
    """All control gear connected to the network"""

    __slots__ = ()
    _instance = None

    def __new__(cls) -> GearBroadcast:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    @classmethod
    def from_frame(cls, f: ForwardFrame) -> Optional[GearBroadcast]:
        if len(f) == 16:
            if f[15:9] == 0x7F:
                return cls()
        return None

    def add_to_frame(self, f: ForwardFrame) -> None:
        if len(f) == 16:
            f[15:9] = 0x7F
        else:
            raise _bad_frame_length

    def __str__(self) -> str:
        return "<broadcast (control gear)>"


# Broadcast alias provided for legacy purposes, new code should avoid
# ambiguity by using either GearBroadcast or DeviceBroadcast
Broadcast = GearBroadcast


class DeviceBroadcast(DeviceAddress):
    """All control devices connected to the network"""

    __slots__ = ()
    _instance = None

    def __new__(cls) -> DeviceBroadcast:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    @classmethod
    def from_frame(cls, f: ForwardFrame) -> Optional[DeviceBroadcast]:
        if len(f) == 24:
            if f[16] and f[23:17] == 0x7F:
                return cls()
        return None

    def add_to_frame(self, f: ForwardFrame) -> None:
        if len(f) == 24:
            f[23:17] = 0x7F
        else:
            raise _bad_frame_length

    def __str__(self) -> str:
        return "<broadcast (control device)>"


class GearBroadcastUnaddressed(GearAddress):
    """All unaddressed control gear

    All control gear in the system that have no short address assigned.
    """

    __slots__ = ()
    _instance = None

    def __new__(cls) -> GearBroadcastUnaddressed:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    @classmethod
    def from_frame(cls, f: ForwardFrame) -> Optional[GearBroadcastUnaddressed]:
        if len(f) == 16:
            if f[15:9] == 0x7E:
                return cls()
        return None

    def add_to_frame(self, f: ForwardFrame) -> None:
        if len(f) == 16:
            f[15:9] = 0x7E
        else:
            raise _bad_frame_length

    def __str__(self) -> str:
        return "<broadcast unaddressed (control gear)>"


# BroadcastUnaddressed alias provided for legacy purposes, new code should
# avoid ambiguity by using either GearBroadcastUnaddressed or
# DeviceBroadcastUnaddressed
BroadcastUnaddressed = GearBroadcastUnaddressed


class DeviceBroadcastUnaddressed(DeviceAddress):
    """All unaddressed control devices

    All control devices in the system that have no short address assigned.
    """

    __slots__ = ()
    _instance = None

    def __new__(cls) -> DeviceBroadcastUnaddressed:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    @classmethod
    def from_frame(cls, f: ForwardFrame) -> Optional[DeviceBroadcastUnaddressed]:
        if len(f) == 24:
            if f[16] and f[23:17] == 0x7E:
                return cls()
        return None

    def add_to_frame(self, f: ForwardFrame) -> None:
        if len(f) == 24:
            f[23:17] = 0x7E
        else:
            raise _bad_frame_length

    def __str__(self) -> str:
        return "<broadcast unaddressed (control device)>"


class GearGroup(GearAddress):
    """All control gear that are members of the specified group"""

    __slots__ = ("_group",)
    _instances: dict[int, GearGroup] = {}
    _group: int

    def __new__(cls, group: int) -> GearGroup:
        if group not in cls._instances:
            if not isinstance(group, int):
                raise ValueError("group must be an integer")
            if group < 0 or group > 15:
                raise ValueError("group must be in the range 0..15")
            cls._instances[group] = super().__new__(cls)
            cls._instances[group]._group = group
        return cls._instances[group]

    @property
    def group(self) -> int:
        return self._group

    @classmethod
    def from_frame(cls, f: ForwardFrame) -> Optional[GearGroup]:
        if len(f) == 16:
            if f[15:13] == 0x4:
                return cls(f[12:9])
        return None

    def add_to_frame(self, f: ForwardFrame) -> None:
        if len(f) == 16:
            f[15:13] = 0x4
            f[12:9] = self._group
        else:
            raise _bad_frame_length

    def __str__(self) -> str:
        return f"<group (control gear) {self._group}>"


# Group alias provided for legacy purposes, new code should avoid ambiguity
# by using either GearGroup or DeviceGroup
Group = GearGroup


class DeviceGroup(DeviceAddress):
    """All control devices that are members of the specified group"""

    __slots__ = ("_group",)
    _instances: dict[int, DeviceGroup] = {}
    _group: int

    def __new__(cls, group: int) -> DeviceGroup:
        if group not in cls._instances:
            if not isinstance(group, int):
                raise ValueError("group must be an integer")
            if group < 0 or group > 31:
                raise ValueError("group must be in the range 0..31")
            cls._instances[group] = super().__new__(cls)
            cls._instances[group]._group = group
        return cls._instances[group]

    @property
    def group(self) -> int:
        return self._group

    @classmethod
    def from_frame(cls, f: ForwardFrame) -> Optional[DeviceGroup]:
        if len(f) == 24:
            if f[16] and f[23:22] == 0x2:
                return cls(f[21:17])
        return None

    def add_to_frame(self, f: ForwardFrame) -> None:
        if len(f) == 24:
            f[23:22] = 0x2
            f[21:17] = self._group
        else:
            raise _bad_frame_length

    def __str__(self) -> str:
        return f"<group (control device) {self._group}>"


class GearShort(GearAddress):
    """
    The control gear that has this address.

    In a correctly configured DALI network, no more than one control
    gear will have a particular short address, and no more than one
    control device will have a particular short address.  The short
    address spaces for control gear and control devices are separate;
    it is legal for a control gear and control device to share a short
    address.
    """

    __slots__ = ("_address",)
    _instances: dict[int, GearShort] = {}
    _address: int

    def __new__(cls, address: int) -> GearShort:
        if address not in cls._instances:
            if not isinstance(address, int):
                raise ValueError("address must be an integer")
            if address < 0 or address > 63:
                raise ValueError("address must be in the range 0..63")
            cls._instances[address] = super().__new__(cls)
            cls._instances[address]._address = address
        return cls._instances[address]

    @property
    def address(self) -> int:
        return self._address

    @classmethod
    def from_frame(cls, f: ForwardFrame) -> Optional[GearAddress]:
        if len(f) == 16:
            if not f[15]:
                return cls(f[14:9])
        return None

    def add_to_frame(self, f: ForwardFrame) -> None:
        if len(f) == 16:
            f[15] = False
            f[14:9] = self._address
        else:
            raise _bad_frame_length

    def __str__(self) -> str:
        return f"<address (control gear) {self._address}>"


# Short alias provided for legacy purposes, new code should avoid ambiguity
# by using either GearShort or DeviceShort
Short = GearShort


class DeviceShort(DeviceAddress):
    """
    The control device that has this address.

    In a correctly configured DALI network, no more than one control
    gear will have a particular short address, and no more than one
    control device will have a particular short address.  The short
    address spaces for control gear and control devices are separate;
    it is legal for a control gear and control device to share a short
    address.
    """

    __slots__ = ("_address",)
    _instances: dict[int, DeviceShort] = {}
    _address: int

    def __new__(cls, address: int) -> DeviceShort:
        if address not in cls._instances:
            if not isinstance(address, int):
                raise ValueError("address must be an integer")
            if address < 0 or address > 63:
                raise ValueError("address must be in the range 0..63")
            cls._instances[address] = super().__new__(cls)
            cls._instances[address]._address = address
        return cls._instances[address]

    @property
    def address(self) -> int:
        return self._address

    @classmethod
    def from_frame(cls, f: ForwardFrame) -> Optional[DeviceShort]:
        if len(f) == 24:
            if f[16] and not f[23]:
                return cls(f[22:17])
        return None

    def add_to_frame(self, f: ForwardFrame) -> None:
        if len(f) == 24:
            f[23] = False
            f[22:17] = self._address
        else:
            raise _bad_frame_length

    def __str__(self) -> str:
        return f"<address (control device) {self._address}>"


from_frame = Address.from_frame


###############################################################################
# Instance bytes
###############################################################################


class Instance:
    _value = -1

    def __init__(self) -> None:
        raise NotImplementedError

    @property
    def value(self) -> int:
        if self._value == -1:
            raise NotImplementedError
        return self._value

    def add_to_frame(self, f: ForwardFrame) -> None:
        raise NotImplementedError

    def __eq__(self, other: object) -> bool:
        if isinstance(other, self.__class__):
            if hasattr(self, "_value") and hasattr(other, "_value"):
                if self._value == other._value:
                    return True
        return False

    def __hash__(self) -> int:
        return hash(self._value)


class ReservedInstance(Instance):
    """A reserved instance byte."""

    def __init__(self, value: int) -> None:
        self._value = value

    def add_to_frame(self, f: ForwardFrame) -> None:
        if len(f) != 24:
            raise _bad_frame_length
        f[15:8] = self._value

    def __str__(self) -> str:
        return "ReservedInstance({:02x})".format(self._value)


class _AddressedInstance(Instance):
    _flags = -1

    def __init__(self, value: int) -> None:
        if not isinstance(value, int):
            raise ValueError("value must be an integer")
        if value < 0 or value > 31:
            raise ValueError("value must be in the range 0..31")
        self._value = value

    def add_to_frame(self, f: ForwardFrame) -> None:
        if self._flags == -1:
            raise NotImplementedError
        if len(f) != 24:
            raise _bad_frame_length
        f[15:8] = self._flags | self._value

    def __str__(self) -> str:
        return "{}({})".format(self.__class__.__name__, self._value)


class _UnaddressedInstance(Instance):
    _val = -1

    def __init__(self) -> None:
        # Do not call superclass __init__()!
        pass

    def add_to_frame(self, f: ForwardFrame) -> None:
        if self._val == -1:
            raise NotImplementedError
        if len(f) != 24:
            raise _bad_frame_length
        f[15:8] = self._val

    def __str__(self) -> str:
        return "{}()".format(self.__class__.__name__)


class InstanceNumber(_AddressedInstance):
    _flags = 0x00


class InstanceGroup(_AddressedInstance):
    _flags = 0x80


class InstanceType(_AddressedInstance):
    _flags = 0xC0


class FeatureInstanceNumber(_AddressedInstance):
    _flags = 0x20


class FeatureInstanceGroup(_AddressedInstance):
    _flags = 0xA0


class FeatureInstanceType(_AddressedInstance):
    _flags = 0x60


class FeatureInstanceBroadcast(_UnaddressedInstance):
    _val = 0xFD


class InstanceBroadcast(_UnaddressedInstance):
    _val = 0xFF


class FeatureDevice(_UnaddressedInstance):
    _val = 0xFC


class Device(_UnaddressedInstance):
    _val = 0xFE


def instance_from_frame(f: ForwardFrame) -> Optional[Instance]:
    if len(f) != 24 or f[16] != 1:
        return None
    flags = f[15:13]
    p = f[12:8]
    b = f[15:8]
    if flags == 0:
        return InstanceNumber(p)
    elif flags == 4:
        return InstanceGroup(p)
    elif flags == 6:
        return InstanceType(p)
    elif flags == 1:
        return FeatureInstanceNumber(p)
    elif flags == 5:
        return FeatureInstanceGroup(p)
    elif flags == 3:
        return FeatureInstanceType(p)
    elif b == 0xFD:
        return FeatureInstanceBroadcast()
    elif b == 0xFF:
        return InstanceBroadcast()
    elif b == 0xFC:
        return FeatureDevice()
    elif b == 0xFE:
        return Device()
    return ReservedInstance(b)
