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

Addressing for firmware transfer is described in IEC 62386-105
section 7.2.  Command frames are 32 bits long and carry their
destination in the most significant byte; they can be addressed to
one of 64 short addresses, to all bus units, or to all bus units that
do not have a short address assigned, in either the control gear or
the control device address space.  There are no group addresses.  See
dali.firmware.
"""

from __future__ import annotations

from typing import Optional
from abc import ABC, abstractmethod
from collections import defaultdict
from enum import IntEnum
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
        # Check explicitly whether the "add_to_frame" method is still
        # abstract — __abstractmethods__ isn't populated at the point
        # that __init_subclass__ is called.
        if getattr(cls.add_to_frame, "__isabstractmethod__", False):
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
    """Base class for control gear addresses

    Control gear is addressed in the 16-bit forward frames of part
    102, and - for short addressing and the two broadcasts - in the
    32-bit firmware transfer frames of part 105.  See
    dali.firmware.general for the part 105 frame layout.
    """

    __slots__ = ()
    supported_frame_sizes = {16}


class DeviceAddress(Address):
    """Base class for control device addresses

    Control devices are addressed in the 24-bit forward frames of
    part 103, and - for short addressing and the two broadcasts - in
    the 32-bit firmware transfer frames of part 105.  See
    dali.firmware.general for the part 105 frame layout.
    """

    __slots__ = ()
    supported_frame_sizes = {24}


class GearBroadcast(GearAddress):
    """All control gear connected to the network"""

    __slots__ = ()
    supported_frame_sizes = {16, 32}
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
        elif len(f) == 32:
            if f[31:25] == 0x7F and not f[24]:
                return cls()
        return None

    def add_to_frame(self, f: ForwardFrame) -> None:
        if len(f) == 16:
            f[15:9] = 0x7F
        elif len(f) == 32:
            f[31:25] = 0x7F
            f[24] = False
        else:
            raise _bad_frame_length

    def __str__(self) -> str:
        return "<broadcast (control gear)>"

    def __repr__(self) -> str:
        return "GearBroadcast()"


# Broadcast alias provided for legacy purposes, new code should avoid
# ambiguity by using either GearBroadcast or DeviceBroadcast
Broadcast = GearBroadcast


class DeviceBroadcast(DeviceAddress):
    """All control devices connected to the network"""

    __slots__ = ()
    supported_frame_sizes = {24, 32}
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
        elif len(f) == 32:
            if f[31:25] == 0x7F and f[24]:
                return cls()
        return None

    def add_to_frame(self, f: ForwardFrame) -> None:
        if len(f) == 24:
            f[23:17] = 0x7F
        elif len(f) == 32:
            f[31:25] = 0x7F
            f[24] = True
        else:
            raise _bad_frame_length

    def __str__(self) -> str:
        return "<broadcast (control device)>"

    def __repr__(self) -> str:
        return "DeviceBroadcast()"


class GearBroadcastUnaddressed(GearAddress):
    """All unaddressed control gear

    All control gear in the system that have no short address assigned.
    """

    __slots__ = ()
    supported_frame_sizes = {16, 32}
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
        elif len(f) == 32:
            if f[31:25] == 0x7E and not f[24]:
                return cls()
        return None

    def add_to_frame(self, f: ForwardFrame) -> None:
        if len(f) == 16:
            f[15:9] = 0x7E
        elif len(f) == 32:
            f[31:25] = 0x7E
            f[24] = False
        else:
            raise _bad_frame_length

    def __str__(self) -> str:
        return "<broadcast unaddressed (control gear)>"

    def __repr__(self) -> str:
        return "GearBroadcastUnaddressed()"


# BroadcastUnaddressed alias provided for legacy purposes, new code should
# avoid ambiguity by using either GearBroadcastUnaddressed or
# DeviceBroadcastUnaddressed
BroadcastUnaddressed = GearBroadcastUnaddressed


class DeviceBroadcastUnaddressed(DeviceAddress):
    """All unaddressed control devices

    All control devices in the system that have no short address assigned.
    """

    __slots__ = ()
    supported_frame_sizes = {24, 32}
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
        elif len(f) == 32:
            if f[31:25] == 0x7E and f[24]:
                return cls()
        return None

    def add_to_frame(self, f: ForwardFrame) -> None:
        if len(f) == 24:
            f[23:17] = 0x7E
        elif len(f) == 32:
            f[31:25] = 0x7E
            f[24] = True
        else:
            raise _bad_frame_length

    def __str__(self) -> str:
        return "<broadcast unaddressed (control device)>"

    def __repr__(self) -> str:
        return "DeviceBroadcastUnaddressed()"


class GearGroup(GearAddress):
    """All control gear that are members of the specified group"""

    __slots__ = ("_group",)
    __match_args__ = ("group",)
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

    def __repr__(self) -> str:
        return f"GearGroup({self._group})"


# Group alias provided for legacy purposes, new code should avoid ambiguity
# by using either GearGroup or DeviceGroup
Group = GearGroup


class DeviceGroup(DeviceAddress):
    """All control devices that are members of the specified group"""

    __slots__ = ("_group",)
    __match_args__ = ("group",)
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

    def __repr__(self) -> str:
        return f"DeviceGroup({self._group})"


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
    __match_args__ = ("address",)
    supported_frame_sizes = {16, 32}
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
        elif len(f) == 32:
            if not f[31] and not f[24]:
                return cls(f[30:25])
        return None

    def add_to_frame(self, f: ForwardFrame) -> None:
        if len(f) == 16:
            f[15] = False
            f[14:9] = self._address
        elif len(f) == 32:
            f[31] = False
            f[30:25] = self._address
            f[24] = False
        else:
            raise _bad_frame_length

    def __str__(self) -> str:
        return f"<address (control gear) {self._address}>"

    def __repr__(self) -> str:
        return f"GearShort({self._address})"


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
    __match_args__ = ("address",)
    supported_frame_sizes = {24, 32}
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
        elif len(f) == 32:
            if not f[31] and f[24]:
                return cls(f[30:25])
        return None

    def add_to_frame(self, f: ForwardFrame) -> None:
        if len(f) == 24:
            f[23] = False
            f[22:17] = self._address
        elif len(f) == 32:
            f[31] = False
            f[30:25] = self._address
            f[24] = True
        else:
            raise _bad_frame_length

    def __str__(self) -> str:
        return f"<address (control device) {self._address}>"

    def __repr__(self) -> str:
        return f"DeviceShort({self._address})"


from_frame = Address.from_frame


###############################################################################
# Instance bytes
###############################################################################


class Instance:
    __slots__ = ("_byte",)
    _instances: dict[int, Instance] = {}
    _byte: int

    def __new__(cls, value: int) -> Instance:
        if cls == Instance:
            raise TypeError("Instance is an abstract base class")
        if value not in cls._instances:
            cls._instances[value] = super().__new__(cls)
            cls._instances[value]._byte = value
        return cls._instances[value]

    def add_to_frame(self, f: ForwardFrame) -> None:
        if len(f) != 24:
            raise _bad_frame_length
        f[15:8] = self._byte


class ReservedInstance(Instance):
    """A reserved instance byte

    The following bit patterns are reserved (see Part 103 Table 2):
     - 010xxxxx
     - 1110xxxx
     - 11110xxx
     - 111110xx
    """
    __slots__ = ()
    __match_args__ = ("value",)

    def __new__(cls, value: int) -> ReservedInstance:
        ok = (value & 0b11100000 == 0b01000000
              or value & 0b11110000 == 0b11100000
              or value & 0b11111000 == 0b11110000
              or value & 0b11111100 == 0b11111000)
        if not ok:
            raise ValueError(f"value 0x{value:02x} is not reserved")
        if value not in cls._instances:
            super().__new__(cls, value)
        inst = cls._instances[value]
        assert isinstance(inst, ReservedInstance)
        return inst

    @property
    def value(self) -> int:
        return self._byte

    def __str__(self) -> str:
        return f"ReservedInstance({self._byte:02x})"

    def __repr__(self) -> str:
        return f"ReservedInstance({self._byte:02x})"


class _AddressedInstance(Instance):
    """An addressed instance byte

    One of the instance byte patterns that includes a number in bits 12:8

    Subclasses define _flags as the value for the instance byte when
    the number in bits 12:8 is zero.
    """
    _flags = -1
    __slots__ = ()
    __match_args__ = ("value",)

    def __new__(cls, value: int) -> _AddressedInstance:
        b = value | cls._flags
        if b not in cls._instances:
            if cls._flags == -1:
                raise TypeError("_AddressedInstance is an abstract base class")
            if not isinstance(value, int):
                raise ValueError("value must be an integer")
            if value < 0 or value > 31:
                raise ValueError("value must be in the range 0..31")
            super().__new__(cls, b)
        inst = cls._instances[b]
        assert isinstance(inst, _AddressedInstance)
        return inst

    @property
    def value(self) -> int:
        return self._byte & 0x1f

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}({self.value})"


class _UnaddressedInstance(Instance):
    """A broadcast instance byte

    Four types of broadcast are defined. Subclasses define _val as the
    value for the instance byte.
    """
    _val = -1
    __slots__ = ()

    def __new__(cls) -> _UnaddressedInstance:
        if cls._val not in cls._instances:
            if cls._val == -1:
                raise TypeError(
                    "_UnaddressedInstance is an abstract base class")
            super().__new__(cls, cls._val)
        inst = cls._instances[cls._val]
        assert isinstance(inst, _UnaddressedInstance)
        return inst

    def __repr__(self) -> str:
        return "{}()".format(self.__class__.__name__)


class InstanceNumber(_AddressedInstance):
    """Instance number

    When used with a device command, addresses a particular instance
    number within the device or devices.

    When used with an event message using scheme 0 or 2, indicates the
    instance number the event is from.
    """
    _flags = 0x00
    __slots__ = ()


class InstanceGroup(_AddressedInstance):
    """Instance group

    When used with a device command, addresses instances within the
    device(s) that are members of the indicated instance
    group. (Instances can be members of up to three instance groups:
    one primary and up to two additional groups.)

    When used with an event message using scheme 4, indicates the
    primary instance group of the instance that the event is from.
    """
    _flags = 0x80
    __slots__ = ()


class InstanceType(_AddressedInstance):
    """Instance type

    When used with a device command, addresses instances within the
    device(s) that have the indicated type. Instance types 1..31 are
    described in IEC 62386 parts 301 to 331.

    When used with an event message using scheme 0, 1, 3 or 4,
    indicates the type of instance the event is from.
    """
    _flags = 0xC0
    __slots__ = ()


class FeatureInstanceNumber(_AddressedInstance):
    """Feature on instance number level
    """
    _flags = 0x20
    __slots__ = ()


class FeatureInstanceGroup(_AddressedInstance):
    """Feature on instance group level
    """
    _flags = 0xA0
    __slots__ = ()


class FeatureInstanceType(_AddressedInstance):
    """Feature on instance type level
    """
    _flags = 0x60
    __slots__ = ()


class FeatureInstanceBroadcast(_UnaddressedInstance):
    """Feature on instance broadcast level
    """
    _val = 0xFD
    __slots__ = ()


class InstanceBroadcast(_UnaddressedInstance):
    """Instance broadcast
    """
    _val = 0xFF
    __slots__ = ()


class FeatureDevice(_UnaddressedInstance):
    """Feature on device level
    """
    _val = 0xFC
    __slots__ = ()


class Device(_UnaddressedInstance):
    """Device
    """
    _val = 0xFE
    __slots__ = ()


def instance_from_frame(f: ForwardFrame) -> Optional[Instance]:
    if len(f) != 24 or f[16] != 1:
        return None
    b = f[15:8]
    if b in Instance._instances:
        return Instance._instances[b]
    flags = f[15:13]
    p = f[12:8]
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


###############################################################################
# Event sources
###############################################################################


class EventScheme(IntEnum):
    """Event Addressing Scheme setting values, as defined in Part 103 Table 8
    """

    instance = 0         # Instance type and number
    device = 1           # Short address and instance type
    device_instance = 2  # Short address and instance number
    device_group = 3     # Device group and instance type
    instance_group = 4   # Instance group and instance type


class EventSource(ABC):
    scheme: EventScheme
    _data: int  # bits 23:10 of a 24-bit frame
    __match_args__ = ("scheme", "data")  # mollify mypy for __repr__

    @abstractmethod
    def __init__(self) -> None:
        ...

    def add_to_frame(self, f: ForwardFrame) -> None:
        if len(f) != 24:
            raise _bad_frame_length
        f[23:10] = self._data

    def __eq__(self, other: object) -> bool:
        return isinstance(other, EventSource) and other._data == self._data

    def __hash__(self) -> int:
        return hash(self._data)

    @classmethod
    def from_frame(cls, f: ForwardFrame) -> Optional[EventSource]:
        if len(f) != 24:
            return None
        if f[16]:
            return None
        if f[23]:
            if not f[22] and not f[15]:
                return EventSourceDeviceGroup(
                    device_group=DeviceGroup(f[21:17]),
                    instance_type=InstanceType(f[14:10]))
            elif not f[22] and f[15]:
                return EventSourceInstance(
                    instance_type=InstanceType(f[21:17]),
                    instance_number=InstanceNumber(f[14:10]))
            elif f[22] and not f[15]:
                return EventSourceInstanceGroup(
                    instance_group=InstanceGroup(f[21:17]),
                    instance_type=InstanceType(f[14:10]))
            # Note: f[22] and f[15] indicates a device power cycle event,
            # but those are decoded separately.
        else:
            # 1, 2
            if f[15]:
                return EventSourceDeviceInstance(
                    short_address=DeviceShort(f[22:17]),
                    instance_number=InstanceNumber(f[14:10]))
            else:
                return EventSourceDevice(
                    short_address=DeviceShort(f[22:17]),
                    instance_type=InstanceType(f[14:10]))
        return None

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(" \
            f"{getattr(self, self.__match_args__[0])!r}, " \
            f"{getattr(self, self.__match_args__[1])!r})"


class EventSourceInstance(EventSource):
    scheme = EventScheme.instance
    __match_args__ = ("instance_number", "instance_type")

    def __init__(self, instance_number: InstanceNumber,
                 instance_type: InstanceType) -> None:
        self._data = 0b10000000100000 \
            | (instance_type.value << 7) \
            | instance_number.value

    @property
    def instance_number(self) -> InstanceNumber:
        return InstanceNumber(self._data & 0x1f)

    @property
    def instance_type(self) -> InstanceType:
        return InstanceType((self._data >> 7) & 0x1f)

    def __str__(self) -> str:
        return f"<instance {self.instance_number.value} " \
            f"[type {self.instance_type.value}]>"


class EventSourceDevice(EventSource):
    scheme = EventScheme.device
    __match_args__ = ("short_address", "instance_type")

    def __init__(self, short_address: DeviceShort,
                 instance_type: InstanceType) -> None:
        self._data = (short_address.address << 7) | instance_type.value

    @property
    def short_address(self) -> DeviceShort:
        return DeviceShort(self._data >> 7)

    @property
    def instance_type(self) -> InstanceType:
        return InstanceType(self._data & 0x1f)

    def __str__(self) -> str:
        return f"<short address {self.short_address.address} " \
            f"[type {self.instance_type.value}]>"


class EventSourceDeviceInstance(EventSource):
    scheme = EventScheme.device_instance
    __match_args__ = ("short_address", "instance_number")

    def __init__(self, short_address: DeviceShort,
                 instance_number: InstanceNumber) -> None:
        self._data = 0b00000000100000 \
            | (short_address.address << 7) \
            | instance_number.value

    @property
    def short_address(self) -> DeviceShort:
        return DeviceShort(self._data >> 7)

    @property
    def instance_number(self) -> InstanceNumber:
        return InstanceNumber(self._data & 0x1f)

    def __str__(self) -> str:
        return f"<short address {self.short_address.address}, " \
            f"instance {self.instance_number.value}>"


class EventSourceDeviceGroup(EventSource):
    scheme = EventScheme.device_group
    __match_args__ = ("device_group", "instance_type")

    def __init__(self, device_group: DeviceGroup,
                 instance_type: InstanceType) -> None:
        self._data = 0b10000000000000 \
            | (device_group.group << 7) \
            | instance_type.value

    @property
    def device_group(self) -> DeviceGroup:
        return DeviceGroup((self._data >> 7) & 0x1f)

    @property
    def instance_type(self) -> InstanceType:
        return InstanceType(self._data & 0x1f)

    def __str__(self) -> str:
        return f"<device group {self.device_group.group} " \
            f"[type {self.instance_type.value}]>"


class EventSourceInstanceGroup(EventSource):
    scheme = EventScheme.instance_group
    __match_args__ = ("instance_group", "instance_type")

    def __init__(self, instance_group: InstanceGroup,
                 instance_type: InstanceType) -> None:
        self._data = 0b11000000000000 \
            | (instance_group.value << 7) \
            | instance_type.value

    @property
    def instance_group(self) -> InstanceGroup:
        return InstanceGroup((self._data >> 7) & 0x1f)

    @property
    def instance_type(self) -> InstanceType:
        return InstanceType(self._data & 0x1f)

    def __str__(self) -> str:
        return f"<instance group {self.instance_group.value} " \
            f"[type {self.instance_type.value}]>"
