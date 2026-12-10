"""Commands, responses and events from IEC 62386 part 103.

Command names are given in the standard in ALL CAPS.  They have been
converted to CamelCase here, for example ALL CAPS -> AllCaps.

Where a command name is or contains an abbreviation, for example DAPC
or DTR0, the abbreviation has been kept in capitals.

Part 103 refers to application controllers and input devices.

An application controller is the part of the control system that makes
the system "work".  Its functions include commissioning and
configuring the system, reacting to changes in the environment based
on information coming from input devices, and changing the behaviour
of control gear using commands defined in part 102.

A control device that includes an application controller has variable
"applicationControllerPresent" set to True; this can be read through
QueryDeviceCapabilities().

Input devices make a system sensitive to changes in its environment by
transmitting event messages.

Input devices have between 1 and 32 "instances"; variable
"numberOfInstances" can be queried using QueryNumberOfInstances().
Control devices that are only application controllers have
numberOfInstances == 0.

Instances have:

 * a number in the range 0..numberOfInstances-1.

 * a type in the range 0..31.  Instance types 1..31 are described in
   IEC 62386 parts 301 to 331.

 * zero or more feature types in the range 32..96.  Feature types are
   described in IEC 62386 parts 332 to 396.

An application controller may define up to 32 "instance groups" which
it may use to address multiple instances at once.  Instances can be
members of up to three instance groups.


Event messages are supported as per part 103, with specific event types
implemented in relevant submodules, e.g. pushbutton.py for part 301.

Messages which have no implementation will still be decoded, but will be
interpreted as an "UnknownEvent" object.
"""
from __future__ import annotations

import warnings
from enum import IntEnum, IntFlag
from typing import Any, Optional, Type

from dali import address, command, frame


class _DeviceCommand(command.Command):
    """A command addressed to a control device."""
    _framesize = 24
    _devicecommands: list[type[_DeviceCommand]] = []

    def __init_subclass__(cls, register_decoder: bool = True) -> None:
        super().__init_subclass__(register_decoder=False)
        if register_decoder:
            cls._devicecommands.append(cls)

    @classmethod
    def from_frame(cls, f: frame.ForwardFrame, devicetype: Optional[int] = None,
                   dev_inst_map: Optional[command.DITM] = None
                   ) -> Optional[_DeviceCommand]:
        # In 24-bit frames, bit 16 is 1 for "commands" (as opposed to "events")
        if not f[16]:
            return None
        for dc in cls._devicecommands:
            r = dc.from_frame(f, dev_inst_map=dev_inst_map)
            if r:
                return r
        return UnknownDeviceCommand(f)

    @staticmethod
    def _check_destination(
            destination: address.DeviceAddress) -> address.DeviceAddress:
        """Check that a valid destination has been specified.

        destination can be a dali.address.Address object with
        add_to_frame method, or (deprecated) an integer which will be
        wrapped in a dali.address.Address object.
        """
        if isinstance(destination, int):
            warnings.warn(
                "passing a plain int as a device address is "
                "no longer supported", DeprecationWarning,
                stacklevel=3)
            destination = address.DeviceShort(destination)
        if isinstance(destination, address.DeviceAddress):
            return destination
        raise ValueError('destination must be an integer or '
                         'dali.address.DeviceAddress object')


class UnknownDeviceCommand(_DeviceCommand):
    """An unknown command addressed to a control device.
    """
    @classmethod
    def from_frame(cls, f: frame.ForwardFrame, devicetype: Optional[int] = None,
                   dev_inst_map: Optional[command.DITM] = None) -> None:
        return None


class InstanceEventFilter(IntFlag):
    """
    A base class for implementing specific event filters, which are used by
    each different instance type. Flags in an InstanceEventFilter enum *must*
    only be powers of two, i.e. each bit can only be named once and there cannot
    be named groups of bits.
    """

    @classmethod
    def dali_width(cls) -> int:
        """Indicates if 8, 16, or 24 bits are needed for this event filter"""

        length = len(cls)
        if length <= 8:
            return 8
        elif length <= 16:
            return 16
        elif length <= 24:
            return 24
        else:
            raise TypeError(
                f"{cls.__name__} from {cls.__module__} has more than 24 bits "
                "defined, this is not allowed"
            )


###############################################################################
# Commands from Table 21 start here
###############################################################################


class _StandardDeviceCommand(_DeviceCommand):
    """A standard command addressed to a control device.

    A command defined in Table 21 of IEC 62386-103 where the instance
    byte (bits 15:8) is set to 0xfe to indicate the command is
    addressed to the device as a whole, not to any particular
    instance.
    """
    _opcode = -1

    def __init__(self, device: address.DeviceAddress) -> None:
        if self._opcode == -1:
            raise NotImplementedError

        self.destination = self._check_destination(device)

        f = frame.ForwardFrame(24, 0x1FE00 | self._opcode)
        self.destination.add_to_frame(f)

        super().__init__(f)

    _opcodes: dict[int, type[_StandardDeviceCommand]] = {}

    def __init_subclass__(cls) -> None:
        super().__init_subclass__(register_decoder=False)
        cls._opcodes[cls._opcode] = cls

    @classmethod
    def from_frame(cls, f: frame.ForwardFrame, devicetype: Optional[int] = None,
                   dev_inst_map: Optional[command.DITM] = None
                   ) -> Optional[_DeviceCommand]:
        if f[16:8] != 0x1FE:
            return None

        addr = address.from_frame(f)

        if addr is None:
            return None
        assert isinstance(addr, address.DeviceAddress)

        cc = cls._opcodes.get(f[7:0])
        if not cc:
            return UnknownDeviceCommand(f)

        return cc(addr)

    def __str__(self) -> str:
        return "%s(%s)" % (self.__class__.__name__, self.destination)


class IdentifyDevice(_StandardDeviceCommand):
    """Identify Device

    Start or restart a 10s procedure that will enable an observer to
    distinguish the control devices running the procedure from those
    of the same type that are not running it. This could be done by
    flashing a LED, sounding a buzzer, etc. — the implementation is
    manufacturer specific.

    The procedure is aborted on reception of "Terminate", "Withdraw"
    or "Reset".
    """
    appctrl = True
    inputdev = True
    sendtwice = True
    _opcode = 0x00


class ResetPowerCycleSeen(_StandardDeviceCommand):
    """Reset Power Cycle Seen

    The powerCycleSeen flag will be reset to False.
    """
    appctrl = True
    inputdev = True
    sendtwice = True
    _opcode = 0x01


class Reset(_StandardDeviceCommand):
    """Reset

    All variables will be changed to their reset values. Execution of
    this command may take up to 300ms before the device starts to
    react properly again to commands.
    """
    appctrl = True
    inputdev = True
    sendtwice = True
    _opcode = 0x10


class ResetMemoryBank(_StandardDeviceCommand):
    """Reset Memory Bank according to DTR0

    If DTR0 = 0 then all implemented and unlocked memory banks except
    memory bank 0 shall be reset.

    In all other cases, the memory bank identified by DTR0 will be
    reset provided it is implemented and unlocked.
    """
    appctrl = True
    inputdev = True
    uses_dtr0 = True
    sendtwice = True
    _opcode = 0x11


class SetShortAddress(_StandardDeviceCommand):
    """Set Short Address according to DTR0

    If DTR0 contains MASK (255) then the short address will be deleted.

    If DTR0 contains a value less than 0x40 then the short address
    will be set to DTR0.

    Otherwise, the short address will not change.

    Note that this is different to the SetShortAddress command used
    for control gear!
    """
    appctrl = True
    inputdev = True
    uses_dtr0 = True
    sendtwice = True
    _opcode = 0x14


class EnableWriteMemory(_StandardDeviceCommand):
    """Enable Write Memory

    writeEnableState shall be set to ENABLED.

    NB there is no command to explicitly disable memory write access;
    any command that is not directly involved with writing to memory
    banks will set writeEnableState to DISABLED.

    The commands that do not set writeEnableState to DISABLED are:

     - WriteMemoryLocation
     - WriteMemoryLocationNoReply
     - DirectWriteMemory
     - DTR0
     - DTR1
     - DTR1DTR0
     - DTR2
     - DTR2DTR1
     - QueryContentDTR0
     - QueryContentDTR1
     - QueryContentDTR2
    """
    appctrl = True
    inputdev = True
    sendtwice = True
    _opcode = 0x15


class EnableApplicationController(_StandardDeviceCommand):
    """Enable Application Controller

    If applicationControllerPresent is True, applicationActive will be
    set to True. Otherwise, the command is ignored.
    """
    appctrl = True
    sendtwice = True
    _opcode = 0x16


class DisableApplicationController(_StandardDeviceCommand):
    """Disable Application Controller

    If applicationControllerPresent is True, applicationActive will be
    set to False. Otherwise, the command is ignored.
    """
    appctrl = True
    sendtwice = True
    _opcode = 0x17


class SetOperatingMode(_StandardDeviceCommand):
    """Set Operating Mode according to DTR0

    operatingMode shall be set to DTR0. Part 103 defines modes 0–0x7f;
    mode 0 is "standard mode" and all other modes in the range are
    reserved. Modes 0x80–0xff are manufacturer-specific modes.
    """
    appctrl = True
    inputdev = True
    uses_dtr0 = True
    sendtwice = True
    _opcode = 0x18


class AddToDeviceGroupsZeroToFifteen(_StandardDeviceCommand):
    """Add To Device Groups 0–15 according to DTR2:DTR1

    Bits set in DTR2:DTR1 will be set in deviceGroups[15:0]. Bits not
    set in DTR2:DTR1 will be left unchanged.
    """
    appctrl = True
    inputdev = True
    uses_dtr1 = True
    uses_dtr2 = True
    sendtwice = True
    _opcode = 0x19


class AddToDeviceGroupsSixteenToThirtyOne(_StandardDeviceCommand):
    """Add To Device Groups 16–31 according to DTR2:DTR1

    Bits set in DTR2:DTR1 will be set in deviceGroups[31:16]. Bits not
    set in DTR2:DTR1 will be left unchanged.
    """
    appctrl = True
    inputdev = True
    uses_dtr1 = True
    uses_dtr2 = True
    sendtwice = True
    _opcode = 0x1A


class RemoveFromDeviceGroupsZeroToFifteen(_StandardDeviceCommand):
    """Remove From Device Groups 0–15 according to DTR2:DTR1

    Bits set in DTR2:DTR1 will be cleared in deviceGroups[15:0]. Bits
    not set in DTR2:DTR1 will be left unchanged.
    """
    appctrl = True
    inputdev = True
    uses_dtr1 = True
    uses_dtr2 = True
    sendtwice = True
    _opcode = 0x1B


class RemoveFromDeviceGroupsSixteenToThirtyOne(_StandardDeviceCommand):
    """Remove From Device Groups 16–31 according to DTR2:DTR1

    Bits set in DTR2:DTR1 will be cleared in deviceGroups[31:16]. Bits
    not set in DTR2:DTR1 will be left unchanged.
    """
    appctrl = True
    inputdev = True
    uses_dtr1 = True
    uses_dtr2 = True
    sendtwice = True
    _opcode = 0x1C


class StartQuiescentMode(_StandardDeviceCommand):
    """Start Quiescent Mode

    In quiescent mode, the control device will not produce any forward
    frames: no commands or event messages will be transmitted,
    regardless of the state of applicationActive or any
    instanceActive.

    Quiescent mode is temporary; it ends 15 minutes (±1.5 minutes)
    after the last StartQuiescentMode is received. It can also be
    ended by StopQuiescentMode.
    """
    appctrl = True
    inputdev = True
    sendtwice = True
    _opcode = 0x1D


class StopQuiescentMode(_StandardDeviceCommand):
    """Stop Quiescent Mode

    Quiescent mode will be ended if it is active.
    """
    appctrl = True
    inputdev = True
    sendtwice = True
    _opcode = 0x1E


class EnablePowerCycleNotification(_StandardDeviceCommand):
    """Enable Power Cycle Notification

    powerCycleNotification will be set to ENABLED.

    Power cycle notifications are an event sent by a device after
    completion of the power-on procedure. They are sent once at
    priority 2.
    """
    appctrl = True
    inputdev = True
    sendtwice = True
    _opcode = 0x1F


class DisablePowerCycleNotification(_StandardDeviceCommand):
    """Disable Power Cycle Notification

    powerCycleNotification will be set to DISABLED.
    """
    appctrl = True
    inputdev = True
    sendtwice = True
    _opcode = 0x20


class SavePersistentVariables(_StandardDeviceCommand):
    """Save Persistent Variables

    All variables identified as non-volatile shall be stored to
    non-volatile memory.  The device might not react to commands for
    up to 300ms after reception of this command.  This command is
    recommended to be used typically after commissioning.
    """
    appctrl = True
    inputdev = True
    sendtwice = True
    _opcode = 0x21


class QueryDeviceStatusResponse(command.BitmapResponse):
    """Control Device Status, as defined in Part 103 Table 15
    """

    bits = [
        "input device error",
        "quiescent mode enabled",
        "short address is mask",
        "application controller active",
        "application controller error",
        "power cycle seen",
        "reset state",
    ]


class QueryDeviceStatus(_StandardDeviceCommand):
    appctrl = True
    inputdev = True
    response = QueryDeviceStatusResponse
    _opcode = 0x30


class QueryApplicationControllerError(_StandardDeviceCommand):
    """Query Application Controller Error

    If no application controller error has occurred then the response
    will be NO.

    If an application controller error has occurred but the device is
    not able to give detailed error information then the response will
    be MASK.

    Otherwise, the response will be a manufacturer-specific value in
    the range 0..254.
    """
    appctrl = True
    inputdev = True
    response = command.OptionalNumericResponseMask
    _opcode = 0x31


class QueryInputDeviceError(_StandardDeviceCommand):
    """Query Input Device Error

    If no input device error has occurred then the response will be NO.

    If an input device error has occurred but the device is not able
    to give detailed error information then the response will be MASK.

    Otherwise, the response will be a manufacturer-specific value in
    the range 0..254.
    """
    appctrl = True
    inputdev = True
    response = command.OptionalNumericResponseMask
    _opcode = 0x32


class QueryMissingShortAddress(_StandardDeviceCommand):
    """Query Missing Short Address

    The response YES means that the device has no short address.
    """
    appctrl = True
    inputdev = True
    response = command.YesNoResponse
    _opcode = 0x33


class QueryVersionNumber(_StandardDeviceCommand):
    """Query Version Number

    The response will be the content of memory bank 0 location 0x17:
    the part 103 version number of all integrated control devices.
    """
    appctrl = True
    inputdev = True
    response = command.NumericResponse
    _opcode = 0x34


class QueryNumberOfInstances(_StandardDeviceCommand):
    """Query Number Of Instances

    The response will be the number of instances implemented by the
    device.
    """
    appctrl = True
    inputdev = True
    response = command.NumericResponse
    _opcode = 0x35


class QueryContentDTR0(_StandardDeviceCommand):
    """Query Content DTR0

    The response will be DTR0.
    """
    appctrl = True
    inputdev = True
    uses_dtr0 = True
    response = command.NumericResponse
    _opcode = 0x36


class QueryContentDTR1(_StandardDeviceCommand):
    """Query Content DTR1

    The response will be DTR1.
    """
    appctrl = True
    inputdev = True
    uses_dtr1 = True
    response = command.NumericResponse
    _opcode = 0x37


class QueryContentDTR2(_StandardDeviceCommand):
    """Query Content DTR2

    The response will be DTR2.
    """
    appctrl = True
    inputdev = True
    uses_dtr2 = True
    response = command.NumericResponse
    _opcode = 0x38


class QueryRandomAddressH(_StandardDeviceCommand):
    """Return the 8 high bits of the random address."""
    appctrl = True
    inputdev = True
    response = command.NumericResponse
    _opcode = 0x39


class QueryRandomAddressM(_StandardDeviceCommand):
    """Return the 8 mid bits of the random address."""
    appctrl = True
    inputdev = True
    response = command.NumericResponse
    _opcode = 0x3A


class QueryRandomAddressL(_StandardDeviceCommand):
    """Return the 8 low bits of the random address."""
    appctrl = True
    inputdev = True
    response = command.NumericResponse
    _opcode = 0x3B


class ReadMemoryLocation(_StandardDeviceCommand):
    """Read Memory Location

    The query is ignored if the addressed memory bank is not
    implemented.

    If executed, the answer will be the content of the memory location
    identified by DTR0 in bank DTR1.  If the addressed location is
    below 0xff, then DTR0 is incremented by 1.
    """
    appctrl = True
    inputdev = True
    uses_dtr0 = True
    uses_dtr1 = True
    response = command.NumericResponse
    _opcode = 0x3C


class QueryApplicationControlEnabled(_StandardDeviceCommand):
    """Query Application Control Enabled

    The answer will be YES if applicationActive is True, otherwise NO.
    """
    appctrl = True
    inputdev = True
    response = command.YesNoResponse
    _opcode = 0x3D


class QueryOperatingMode(_StandardDeviceCommand):
    """Query Operating Mode

    The answer will be the operating mode.
    """
    appctrl = True
    inputdev = True
    response = command.NumericResponse
    _opcode = 0x3E


class QueryManufacturerSpecificMode(_StandardDeviceCommand):
    """Query Manufacturer Specific Mode

    The answer will be YES if the operating mode is in the range
    0x80..0xff, otherwise NO.
    """
    appctrl = True
    inputdev = True
    response = command.YesNoResponse
    _opcode = 0x3F


class QueryQuiescentMode(_StandardDeviceCommand):
    """Query Quiescent Mode

    The answer will be YES if the device is in quiescent mode.
    """
    appctrl = True
    inputdev = True
    response = command.YesNoResponse
    _opcode = 0x40


class QueryDeviceGroupsZeroToSeven(_StandardDeviceCommand):
    """Query Device Groups Zero To Seven

    The answer will be deviceGroups[7:0].
    """
    appctrl = True
    inputdev = True
    response = command.NumericResponse
    _opcode = 0x41


class QueryDeviceGroupsEightToFifteen(_StandardDeviceCommand):
    """Query Device Groups Eight To Fifteen

    The answer will be deviceGroups[15:8].
    """
    appctrl = True
    inputdev = True
    response = command.NumericResponse
    _opcode = 0x42


class QueryDeviceGroupsSixteenToTwentyThree(_StandardDeviceCommand):
    """Query Device Groups Sixteen To Twenty Three

    The answer will be deviceGroups[23:16].
    """
    appctrl = True
    inputdev = True
    response = command.NumericResponse
    _opcode = 0x43


class QueryDeviceGroupsTwentyFourToThirtyOne(_StandardDeviceCommand):
    """Query Device Groups Twenty Four To Thirty One

    The answer will be deviceGroups[31:24].
    """
    appctrl = True
    inputdev = True
    response = command.NumericResponse
    _opcode = 0x44


class QueryPowerCycleNotification(_StandardDeviceCommand):
    """Query Power Cycle Nofication

    The answer will be YES if the power cycle notification is enabled.
    """
    appctrl = True
    inputdev = True
    response = command.YesNoResponse
    _opcode = 0x45


class QueryDeviceCapabilitiesResponse(command.BitmapResponse):
    """Control Device Capabilities, as defined in Part 103 Table 14
    """

    bits = [
        "application controller present",
        "number instances greater than zero",
        "application controller always active",  # XXX where is this defined?
        # It's not in part 103:2014.
    ]


class QueryDeviceCapabilities(_StandardDeviceCommand):
    appctrl = True
    inputdev = True
    response = QueryDeviceCapabilitiesResponse
    _opcode = 0x46


class QueryExtendedVersionNumber(_StandardDeviceCommand):
    """Query Extended Version Number according to DTR0

    Answers with the version number of part 3xx of IEC 62386
    implemented by this device, where xx is given by DTR0.

    If Part 3xx is not implemented the answer will be NO.
    """
    appctrl = True
    inputdev = True
    uses_dtr0 = True
    response = command.OptionalNumericResponse
    _opcode = 0x47


class QueryResetState(_StandardDeviceCommand):
    """Query Reset State

    The answer will be YES if resetState is True.
    """
    appctrl = True
    inputdev = True
    response = command.YesNoResponse
    _opcode = 0x48


class _StandardInstanceCommand(_DeviceCommand):
    """A standard command addressed to a control device instance."""

    _opcode = -1

    def __init__(self, device: address.DeviceAddress,
                 instance: address.Instance) -> None:
        if self._opcode == -1:
            raise NotImplementedError

        self.destination = self._check_destination(device)
        if not isinstance(instance, address.Instance):
            raise ValueError("instance must be a dali.address.Instance object")
        self.instance = instance

        f = frame.ForwardFrame(24, 0x10000 | self._opcode)
        self.destination.add_to_frame(f)
        self.instance.add_to_frame(f)

        super().__init__(f)

    _opcodes: dict[int, Type[_StandardInstanceCommand]] = dict()

    def __init_subclass__(cls) -> None:
        super().__init_subclass__(register_decoder=False)
        cls._opcodes[cls._opcode] = cls

    @classmethod
    def from_frame(cls, f: frame.ForwardFrame, devicetype: Optional[int] = None,
                   dev_inst_map: Optional[command.DITM] = None
                   ) -> Optional[_DeviceCommand]:
        # In 24-bit frames, bit 16 is 1 for "commands" (as opposed to "events")
        if not f[16]:
            return None

        addr = address.from_frame(f)
        instance = address.instance_from_frame(f)

        if addr is None or instance is None:
            return None

        assert isinstance(addr, address.DeviceAddress)

        cc = cls._opcodes.get(f[7:0])
        if not cc:
            return UnknownDeviceCommand(f)

        return cc(addr, instance)

    def __str__(self) -> str:
        return "{}({}, {})".format(
            self.__class__.__name__, self.destination, self.instance)


class SetEventPriority(_StandardInstanceCommand):
    """Set Event Priority according to DTR0

    If DTR0 is in the range 2..5 then future events from this instance will
    be sent with that priority.

    Otherwise, the command will be ignored.
    """
    inputdev = True
    uses_dtr0 = True
    sendtwice = True
    _opcode = 0x61


class EnableInstance(_StandardInstanceCommand):
    """Enable Instance

    instanceActive shall be set to True.
    """
    inputdev = True
    sendtwice = True
    _opcode = 0x62


class DisableInstance(_StandardInstanceCommand):
    """Disable Instance

    instanceActive shall be set to False.
    """
    inputdev = True
    sendtwice = True
    _opcode = 0x63


class SetPrimaryInstanceGroup(_StandardInstanceCommand):
    """Set Primary Instance Group according to DTR0

    If DTR0 is in the range 0..31 then the instance's primary group
    will be set to DTR0.

    If DTR0 is MASK then the instance's primary group will be unset.
    """
    inputdev = True
    uses_dtr0 = True
    sendtwice = True
    _opcode = 0x64


class SetInstanceGroup1(_StandardInstanceCommand):
    """Set Instance Group 1 according to DTR0

    If DTR0 is in the range 0..31 then the instance's second group
    will be set to DTR0.

    If DTR0 is MASK then the instance's second group will be unset.
    """
    inputdev = True
    uses_dtr0 = True
    sendtwice = True
    _opcode = 0x65


class SetInstanceGroup2(_StandardInstanceCommand):
    """Set Instance Group 2 according to DTR0

    If DTR0 is in the range 0..31 then the instance's third group will
    be set to DTR0.

    If DTR0 is MASK then the instance's third group will be unset.
    """
    inputdev = True
    uses_dtr0 = True
    sendtwice = True
    _opcode = 0x66


class SetEventScheme(_StandardInstanceCommand):
    """Set Event Scheme

    If DTR0 is in the range 0..4 then future events from the instance
    will follow the specified addressing scheme if possible.

    Otherwise, the command will be ignored.

    Addressing schemes are described in Part 103 Table 8; see the
    EventScheme enum for more information.
    """
    inputdev = True
    uses_dtr0 = True
    sendtwice = True
    _opcode = 0x67


class SetEventFilter(_StandardInstanceCommand):
    """Set Event Filter

    Set the instance event filter according to DTR2:DTR1:DTR0. The
    meaning of the bits in the filter is defined in the appropriate
    Part 3xx. The width of the filter may be declared as lower than 24
    bits in the Part 3xx; if it is declared as 16 bits then DTR2 is
    ignored by this command, and if it is declared as 8 bits then both
    DTR2 and DTR1 are ignored.
    """
    inputdev = True
    uses_dtr0 = True
    uses_dtr1 = True
    uses_dtr2 = True
    sendtwice = True
    _opcode = 0x68


class QueryInstanceType(_StandardInstanceCommand):
    """Query Instance Type

    The answer is instanceType. Type 0 is "generic"; types 1 to 31 are
    described in IEC 62386 Parts 301 to 331.
    """
    inputdev = True
    response = command.NumericResponse
    _opcode = 0x80


class QueryResolution(_StandardInstanceCommand):
    """Query Resolution

    The answer is the resolution of the instance, in the range 1..255.
    """
    inputdev = True
    response = command.NumericResponse
    _opcode = 0x81


class QueryInstanceError(_StandardInstanceCommand):
    """Query Instance Error

    If no error has occurred then the answer will be NO.

    If an error has occurred, but the instance is not able to give
    detailed error information then the answer will be MASK.

    Otherwise, the answer is instance type specific and is described
    in the appropriate Part 3xx of the standard.
    """
    inputdev = True
    response = command.OptionalNumericResponseMask
    _opcode = 0x82


class QueryInstanceStatusResponse(command.BitmapResponse):
    """Instance Status, as defined in Part 103 Table 16
    """

    bits = [
        "instance error",
        "instance active",
    ]


class QueryInstanceStatus(_StandardInstanceCommand):
    """Query Instance Status

    Replies with the instance status as defined in Part 103 Table 16.
    """
    inputdev = True
    response = QueryInstanceStatusResponse
    _opcode = 0x83


class QueryEventPriority(_StandardInstanceCommand):
    """Query Event Priority

    The answer is the priority with which events from the instance
    will be sent, in the range 2..5.
    """
    inputdev = True
    response = command.NumericResponse
    _opcode = 0x84


class QueryInstanceEnabled(_StandardInstanceCommand):
    """Query Instance Enabled

    The answer will be YES if at least one of the addressed instances
    is has instanceActive set to True; otherwise NO.
    """
    inputdev = True
    response = command.YesNoResponse
    _opcode = 0x86


class QueryPrimaryInstanceGroup(_StandardInstanceCommand):
    """Query Primary Instance Group

    Answers with the instance's primary group in the range 0..31, or
    MASK if the instance does not have a primary group.

    The primary group is used when sending events from the instance,
    if event scheme 4 has been selected.
    """
    inputdev = True
    response = command.NumericResponseMask
    _opcode = 0x88


class QueryInstanceGroup1(_StandardInstanceCommand):
    """Query Instance Group 1

    Answers with the instance's second group in the range 0..31, or
    MASK if the instance does not have a second group.
    """
    inputdev = True
    response = command.NumericResponseMask
    _opcode = 0x89


class QueryInstanceGroup2(_StandardInstanceCommand):
    """Query Instance Group 2

    Answers with the instance's third group in the range 0..31, or
    MASK if the instance does not have a third group.
    """
    inputdev = True
    response = command.NumericResponseMask
    _opcode = 0x8A


class EventScheme(IntEnum):
    """Event Addressing Scheme setting values, as defined in Part 103 Table 8
    """

    instance = 0         # Instance type and number
    device = 1           # Short address and instance type
    device_instance = 2  # Short address and instance number
    device_group = 3     # Device group and instance type
    instance_group = 4   # Instance group and instance type


class QueryEventSchemeResponse(command.EnumResponse):
    """A response object corresponding to a QueryEventScheme message
    """

    enumerator = EventScheme


class QueryEventScheme(_StandardInstanceCommand):
    """Query Event Scheme

    Replies with the event scheme selected for the instance, in the
    range 0..4.
    """
    inputdev = True
    response = QueryEventSchemeResponse
    _opcode = 0x8B


class QueryInputValue(_StandardInstanceCommand):
    """Query Input Value

    The instance latches a new inputValue and replies with the most
    significant byte of this value.

    If the query addresses multiple instances within the the device,
    it is ignored.
    """
    inputdev = True
    response = command.NumericResponse
    _opcode = 0x8C


class QueryInputValueLatch(_StandardInstanceCommand):
    """Query Input Value Latch

    The instance replies with the next most significant byte from the
    latched inputValue.

    If the least significant byte of the latched inputValue has
    already been sent, the answer is NO.

    If the query addresses multiple instances within the device, it is ignored.
    """
    inputdev = True
    response = command.OptionalNumericResponse
    _opcode = 0x8D


class QueryFeatureType(_StandardInstanceCommand):
    """Query Feature Type

    The standard allows for the future publication of feature
    extensions, which extend or alter the specification. These will be
    published in parts 332 to 396 of the standard.

    If the instance does not implement any Part 3xx features, the
    answer is 254.

    If the instance implements one Part 3xx feature, the answer is the
    feature number (eg. 32 for Part 332) in the range 32..96.

    If the instance implements multiple Part 3xx features, the answer
    is MASK.
    """
    inputdev = True
    response = command.NumericResponseMask
    _opcode = 0x8E


class QueryNextFeatureType(_StandardInstanceCommand):
    """Query Next Feature Type

    If directly preceded by QueryFeatureType, and more than one
    feature is supported, replies with the lowest feature number.

    If directly preceded by QueryNextFeatureType, and not all features
    have been reported, replies with the next lowest feature number.

    If directly preceded by QueryNextFeatureType, and all features
    have been reported, replies with 254.

    In all other cases, replies with NO.

    A sequence of QueryFeatureType and QueryNextFeatureType must be
    sent with same address/instance combination, and should be sent as
    a transaction.
    """
    inputdev = True
    response = command.OptionalNumericResponse
    _opcode = 0x8F


class QueryEventFilterZeroToSeven(_StandardInstanceCommand):
    """Query Event Filter Zero To Seven

    Replies with eventFilter[7:0].
    """
    inputdev = True
    response = command.NumericResponse
    _opcode = 0x90


QueryEventFilterL = QueryEventFilterZeroToSeven


class QueryEventFilterEightToFifteen(_StandardInstanceCommand):
    """Query Event Filter Eight To Fifteen

    Replies with eventFilter[15:8].
    """
    inputdev = True
    response = command.NumericResponse
    _opcode = 0x91


QueryEventFilterM = QueryEventFilterEightToFifteen


class QueryEventFilterSixteenToTwentyThree(_StandardInstanceCommand):
    """Query Event Filter Sixteen To Twenty Three

    Replies with eventFilter[23:16].
    """
    inputdev = True
    response = command.NumericResponse
    _opcode = 0x92


QueryEventFilterH = QueryEventFilterSixteenToTwentyThree


###############################################################################
# Commands from Table 22 start here
###############################################################################


class _SpecialDeviceCommand(_DeviceCommand):
    _addr = -1
    _instance = -1
    _opcode = 0x00

    def __init__(self) -> None:
        if self._addr == -1 or self._instance == -1:
            raise NotImplementedError
        super().__init__(
            frame.ForwardFrame(24, (self._addr, self._instance, self._opcode))
        )

    @classmethod
    def from_frame(cls, f: frame.ForwardFrame, devicetype: Optional[int] = None,
                   dev_inst_map: Optional[command.DITM] = None
                   ) -> Optional[_SpecialDeviceCommand]:
        # There is scope to speed this up using a dict, but we will
        # have to treat the OneParam and TwoParam subclasses
        # carefully!
        if cls == _SpecialDeviceCommand:
            return None
        if f[23:16] == cls._addr and f[15:8] == cls._instance \
           and f[7:0] == 0x00:
            return cls()
        return None

    def __str__(self) -> str:
        return "{}()".format(self.__class__.__name__)


class _SpecialDeviceCommandOneParam(_SpecialDeviceCommand):
    def __init__(self, param: int) -> None:
        if not isinstance(param, int):
            raise ValueError("parameter must be an integer")
        if param < 0 or param > 255:
            raise ValueError("parameter must be in the range 0..255")
        self._opcode = param
        super().__init__()

    @classmethod
    def from_frame(cls, f: frame.ForwardFrame, devicetype: Optional[int] = None,
                   dev_inst_map: Optional[command.DITM] = None
                   ) -> Optional[_SpecialDeviceCommandOneParam]:
        if cls == _SpecialDeviceCommandOneParam:
            return None
        if f[23:16] == cls._addr and f[15:8] == cls._instance:
            return cls(f[7:0])
        return None

    @property
    def param(self) -> int:
        return self._opcode

    def __str__(self) -> str:
        return "{}({:02x})".format(self.__class__.__name__, self._opcode)


class _SpecialDeviceCommandTwoParam(_SpecialDeviceCommand):
    def __init__(self, a: int, b: int) -> None:
        if not isinstance(a, int) or not isinstance(b, int):
            raise ValueError("parameters must be integers")
        if a < 0 or a > 255 or b < 0 or b > 255:
            raise ValueError("parameters must be in the range 0..255")
        self._instance = a
        self._opcode = b
        super().__init__()

    @classmethod
    def from_frame(cls, f: frame.ForwardFrame, devicetype: Optional[int] = None,
                   dev_inst_map: Optional[command.DITM] = None
                   ) -> Optional[_SpecialDeviceCommandTwoParam]:
        if cls == _SpecialDeviceCommandTwoParam:
            return None
        if f[23:16] == cls._addr:
            return cls(f[15:8], f[7:0])
        return None

    @property
    def param_1(self) -> int:
        return self._instance

    @property
    def param_2(self) -> int:
        return self._opcode

    def __str__(self) -> str:
        return "{}({:02x}, {:02x})".format(
            self.__class__.__name__, self._instance, self._opcode)


class Terminate(_SpecialDeviceCommand):
    """Terminate

    Initialisation and identification will be terminated on reception
    of this command. Other processes described in parts 3xx could be
    terminated as well.
    """
    _addr = 0xC1
    _instance = 0x00


class Initialise(_SpecialDeviceCommandOneParam):
    """Initialise

    This command will start or re-trigger a timer for 15 minutes;
    addressing commands will only be processed within this period.

    If broadcast is set to True then all devices will enter
    initialisation state. If broadcast is False, all unaddressed
    devices will enter initialisation state if address is None;
    otherwise only devices with the specified address will enter
    initialisation state.
    """
    _addr = 0xC1
    _instance = 0x01
    sendtwice = True

    def __init__(self, broadcast: bool = False,
                 address: Optional[int] = None) -> None:
        if broadcast and address is not None:
            raise ValueError("can't specify address when broadcasting")
        if address is not None:
            if not isinstance(address, int):
                raise ValueError("address must be an integer")
            if address < 0 or address > 63:
                raise ValueError("address must be in the range 0..63")
        self.broadcast = broadcast
        self.address = address
        if self.broadcast:
            b = 0xff
        elif self.address is None:
            b = 0x7f
        else:
            b = self.address
        super().__init__(b)

    @classmethod
    def from_frame(cls, f: frame.ForwardFrame, devicetype: Optional[int] = None,
                   dev_inst_map: Optional[command.DITM] = None
                   ) -> Optional[Initialise]:
        if f[23:16] == cls._addr and f[15:8] == cls._instance:
            if f[7:0] == 0xff:
                return cls(broadcast=True)
            if f[7:0] == 0x7f:
                return cls(broadcast=False)
            if f[7:6] == 0:
                return cls(address=f[5:0])
        return None


class Randomise(_SpecialDeviceCommand):
    """Randomise

    Devices in initialisation state will generate a random number in
    the range 0..0xfffffe and store it as their random address. This
    command may take up to 100ms to execute.
    """
    _addr = 0xC1
    _instance = 0x02
    sendtwice = True


class Compare(_SpecialDeviceCommand):
    """Compare

    Devices in initialisation state that are not withdrawn will answer
    YES if their random address is less than or equal to the search
    address, otherwise they will answer NO.
    """
    _addr = 0xC1
    _instance = 0x03
    response = command.YesNoResponse


class Withdraw(_SpecialDeviceCommand):
    """Withdraw

    Devices in initialisation state where their random address is
    equal to the search address will cease to answer YES to Compare
    commands.
    """
    _addr = 0xC1
    _instance = 0x04


class SearchAddrH(_SpecialDeviceCommandOneParam):
    """Set the high 8 bits of the search address."""
    _addr = 0xC1
    _instance = 0x05


class SearchAddrM(_SpecialDeviceCommandOneParam):
    """Set the mid 8 bits of the search address."""
    _addr = 0xC1
    _instance = 0x06


class SearchAddrL(_SpecialDeviceCommandOneParam):
    """Set the low 8 bits of the search address."""
    _addr = 0xC1
    _instance = 0x07


class ProgramShortAddress(_SpecialDeviceCommandOneParam):
    """Program Short Address

    Devices in initialisation state where the random address is equal
    to the search address will set their short address to the command
    parameter, if the command parameter is a valid short address.
    """
    _addr = 0xC1
    _instance = 0x08


class VerifyShortAddress(_SpecialDeviceCommandOneParam):
    """Verify Short address

    Devices in initialisation state where the random address is equal
    to the search address will answer YES if their short address is
    equal to the command parameter.
    """
    _addr = 0xC1
    _instance = 0x09
    response = command.YesNoResponse


class QueryShortAddress(_SpecialDeviceCommand):
    """Query Short Address

    Devices in initialisation state where the random address is equal
    to the search address will respond with their short address.
    """
    _addr = 0xC1
    _instance = 0x0A
    response = command.NumericResponse


class WriteMemoryLocation(_SpecialDeviceCommandOneParam):
    """Write Memory Location

    This command will be ignored if the addressed memory bank is not
    implemented, or writeEnableState is DISABLED.

    If the command is executed then the control gear will write data
    into the memory location identified by DTR0 in bank DTR1 and
    return data as an answer.

    If the location is not implemented, above the last accessible
    location, locked or not writeable, the answer will be NO
    (represented by None).

    If the location addressed is below 0xff, then DTR0 will be
    incremented by 1.
    """
    _addr = 0xC1
    _instance = 0x20
    uses_dtr0 = True
    uses_dtr1 = True
    response = command.OptionalNumericResponse


class WriteMemoryLocationNoReply(_SpecialDeviceCommandOneParam):
    """Write Memory Location No Reply

    Identical to WriteMemoryLocation except no response will ever be
    generated.
    """
    _addr = 0xC1
    _instance = 0x21
    uses_dtr0 = True
    uses_dtr1 = True


class DTR0(_SpecialDeviceCommandOneParam):
    """DTR0

    A broadcast command to set the value of the DTR0 register.
    """
    _addr = 0xC1
    _instance = 0x30
    uses_dtr0 = True


class DTR1(_SpecialDeviceCommandOneParam):
    """DTR1

    A broadcast command to set the value of the DTR1 register.
    """
    _addr = 0xC1
    _instance = 0x31
    uses_dtr1 = True


class DTR2(_SpecialDeviceCommandOneParam):
    """DTR2

    A broadcast command to set the value of the DTR2 register.
    """
    _addr = 0xC1
    _instance = 0x32
    uses_dtr2 = True


class SendTestframe(_SpecialDeviceCommandOneParam):
    """Send Testframe

    Instructs all devices to transmit one or more frames; note that
    this command does not have an address, it is executed by all
    connected devices.

    The parameter is a bitfield CTARRPPP:

     - C must be 0
     - T is 1 to send frames as a transaction
     - A is 1 to send a 16-bit frame, 0 to send a 24-bit frame
     - RR is the number of additional times to send the frame (i.e. 0 means
       "send one time", 1 means "send twice")
     - PPP is the priority to use to send the transaction (if T is 1) or
       each frame (if T is 0), in the range 2..5

    The command will be ignored if C is 1, PPP is outside the range
    2..5, or A is 1 and the variable "applicationControllerPresent" is
    False.

    A 24-bit frame will be sent using DTR0 for the address byte, DTR1
    for the instance byte, and DTR2 for the opcode byte.

    A 16-bit frame will be sent using DTR0 for the address byte and
    DTR1 for the opcode byte.

    The command is only executed once per bus device, independent of
    the number of logical devices or instances. It is intended for use
    during test procedures, to test multi-master transmission and
    collision detection.

    """
    _addr = 0xC1
    _instance = 0x33
    uses_dtr0 = True
    uses_dtr1 = True
    uses_dtr2 = True


class DirectWriteMemory(_SpecialDeviceCommandTwoParam):
    """Direct Write Memory

    This command is ignored if the memory bank identified by DTR1 is
    not implemented, or writeEnableState is DISABLED.

    The command copies the first parameter to DTR0, then proceeds as
    for WriteMemoryLocation using the second parameter.
    """
    _addr = 0xC5
    uses_dtr0 = True
    uses_dtr1 = True
    response = command.OptionalNumericResponse


class DTR1DTR0(_SpecialDeviceCommandTwoParam):
    """DTR1:DTR0

    A broadcast command that sets DTR1 to the first parameter and DTR0
    to the second parameter.
    """
    _addr = 0xC7
    uses_dtr0 = True
    uses_dtr1 = True


class DTR2DTR1(_SpecialDeviceCommandTwoParam):
    """DTR2:DTR1

    A broadcast command that sets DTR2 to the first parameter and DTR1
    to the second parameter.
    """
    _addr = 0xC9
    uses_dtr1 = True
    uses_dtr2 = True


# XXX how should we represent a Device power cycle event (part 103
# section 9.6.2) ?


class _Event(command.Command):
    """An event message from a control device

    Event messages are sent by control devices to indicate an event
    has occurred (for example a button press) or a measurement has
    changed.

    There are five schemes used to indicate the event source:

    - 0: Instance type and instance number
    - 1: Short address and instance type
    - 2: Short address and instance number
    - 3: Device group and instance type
    - 4: Instance group and instance type

    These event schemes are listed in the EventScheme enum.
    """

    # 'enabled_by' optionally holds a reference to an element in an
    # enum which, when used with the appropriate 'SetEventFilter'
    # sequence, flags if this event is enabled. Not all subclasses
    # will implement this, for example if there is not a one-to-one
    # relationship between class and event type.
    enabled_by: Optional[InstanceEventFilter] = None

    _framesize = 24
    # '__init_subclass__()' will add to this dict to maintain a
    # mapping of 'instance type' codes to the Python class which
    # implements that type
    _instance_types: dict[int, type[_Event]] = {}

    # Identifying information, not all will be present for each message
    _short_address: Optional[address.DeviceShort] = None
    _instance_number = None
    _instance_group = None
    _device_group = None
    # Instance Type and Event Info will be overridden in subclasses
    _instance_type: Optional[int] = None
    _event_info = -1

    def __init__(
        self,
        *,
        short_address: Optional[address.DeviceShort] = None,
        instance_number: Optional[int] = None,
        instance_group: Optional[int] = None,
        device_group: Optional[int] = None,
        data: Any = None,
    ) -> None:
        if isinstance(self, (AmbiguousInstanceType, UnknownEvent)):
            # Start with an empty frame for these edge-case types, the rest will
            # be filled in later to make the frame survive a round-trip
            f = frame.ForwardFrame(24, 0)
        elif self._event_info == -1:
            raise NotImplementedError
        else:
            f = frame.ForwardFrame(24, self._event_info)

        if short_address is not None:
            # If specifying short address, the instance type is implicitly known
            # already through the class type. Other properties are not allowed.
            if device_group is not None:
                raise ValueError(
                    "Must not specify 'device group' with 'short address'"
                )
            elif instance_group is not None:
                raise ValueError(
                    "Must not specify 'instance group' with 'short address'"
                )

            if instance_number is None:
                # Using "Device" scheme
                f[14:10] = self.instance_type
                # 'Device' scheme: bit 23 = 0, bit 15 = 0
                f[23] = False
                f[15] = False
            else:
                # Using "Device/Instance" scheme
                self._instance_number = instance_number
                f[14:10] = instance_number
                # 'Device/Instance' scheme: bit 23 = 0, bit 15 = 1
                f[23] = False
                f[15] = True

            if isinstance(short_address, address.DeviceShort):
                self._short_address = short_address
            else:
                warnings.warn("Passing short_address as an int to an Event "
                              "is no longer supported", DeprecationWarning,
                              stacklevel=2)
                self._short_address = address.DeviceShort(short_address)
            assert self.short_address is not None
            self.short_address.add_to_frame(f)

        elif device_group is not None:
            # If specifying device group, the instance type is implicitly
            # known already through the class type. Other properties are not
            # allowed.
            if instance_number is not None:
                raise ValueError(
                    "Must not specify 'instance number' with 'device group'"
                )
            elif instance_group is not None:
                raise ValueError(
                    "Must not specify 'instance group' with 'device group'"
                )
            self._device_group = device_group
            # In the 'device group' scheme, the instance type is in bits 14:10
            f[14:10] = self.instance_type
            # Then the device group is bits 21:17
            f[21:17] = device_group
            # 'device group' scheme: bit 23 = 1, bit 22 = 0, bit 15 = 0
            f[23] = True
            f[22] = False
            f[15] = False

        elif instance_group is not None:
            # If specifying instance group, the instance type is implicitly
            # known already through the class type. Other properties are not
            # allowed.
            if instance_number is not None:
                raise ValueError(
                    "Must not specify 'instance number' with 'instance group'"
                )
            self._instance_group = instance_group
            # In the 'instance group' scheme, the instance type is in bits 14:10
            f[14:10] = self.instance_type
            # Then the instance group is in bits 21:17
            f[21:17] = instance_group
            # 'instance group' scheme: bit 23 = 1, bit 22 = 1, bit 15 = 0
            f[23] = True
            f[22] = True
            f[15] = False

        elif instance_number is not None:
            # If specifying instance number, the instance type is implicitly
            # known already through the class type. Other properties are not
            # allowed, these have been checked already in the previous
            # statements.
            self._instance_number = instance_number
            # In the 'instance' scheme, the instance type is in bits 21:17
            f[21:17] = self.instance_type
            # Then the instance number is in bits 14:10
            f[14:10] = instance_number
            # 'instance' scheme: bit 23 = 1, bit 22 = 0, bit 15 = 1
            f[23] = True
            f[22] = False
            f[15] = True

        else:
            raise ValueError(
                "No valid combination of 'instance number', 'short address', "
                "'device group' or 'instance group'"
            )

        # Each instance type has a class that knows what to do to handle data
        self._set_event_data(data, f)

        super().__init__(f)

    def _set_event_data(
            self,
            set_data: Any,
            set_frame: frame.ForwardFrame) -> None:
        """
        Overridden in subclasses which have data to include in the 10 bits of
        event information, by default does nothing
        """
        return

    @property
    def event_data(self) -> Any:
        """
        Overridden in subclasses which have data, primarily used to format
        data in a suitable way for the __repr__ method
        """
        return

    @property
    def short_address(self) -> Optional[address.DeviceShort]:
        return self._short_address

    @property
    def instance_type(self) -> int:
        assert self._instance_type is not None
        return self._instance_type

    @property
    def device_group(self) -> Optional[int]:
        return self._device_group

    @property
    def instance_group(self) -> Optional[int]:
        return self._instance_group

    @property
    def instance_number(self) -> Optional[int]:
        return self._instance_number

    def __init_subclass__(cls) -> None:
        super().__init_subclass__(register_decoder=False)
        # Don't register UnknownEvent, no message should be decoded as this
        if cls.__name__ == "UnknownEvent":
            return
        if cls._instance_type is not None:
            cls._instance_types[cls._instance_type] = cls

    @classmethod
    def get_instance_type_class(
        cls, instance_type: int
    ) -> Optional[type[_Event]]:
        return cls._instance_types.get(instance_type)

    @classmethod
    def from_event_data(cls, event_data: int) -> Optional[type[_Event]]:
        """
        Takes a given set of event data, and returns a class which is
        intended to contain that data. For some event types this might just
        be a mapping, i.e. for events where each possible value represents a
        different event. For some other events which have data, the returned
        class could be the same for multiple data.

        If the event_data is not valid, returns None.
        """
        raise NotImplementedError(
            "'from_event_data()' must be implemented in a subclass"
        )

    @classmethod
    def from_frame(
        cls, f: frame.ForwardFrame, devicetype: Optional[int] = None,
        dev_inst_map: Optional[command.DITM] = None
    ) -> Optional[_Event]:
        # In 24-bit frames, bit 16 is 0 for "events"
        if f[16] != 0:
            return None

        short_address = None
        instance_number = None
        instance_group = None
        instance_type = None
        device_group = None
        data = f[9:0]

        # Refer to Part 103 Table 3, Event Scheme / Source identification
        if f[23] == 0 and f[15] == 0:
            # "Device", has short address and instance type. This means the
            # event information can be decoded without further context.
            instance_type = f[14:10]
            short_address = address.DeviceShort(f[22:17])
        elif f[23] == 0 and f[15] == 1:
            # "Device/instance", has short address and instance number.
            # NOTE: Further contextual information is needed to decode,
            # since the event information cannot be inferred just from this
            # message alone!
            instance_number = f[14:10]
            short_address = address.DeviceShort(f[22:17])

            if dev_inst_map is not None:
                instance_type = dev_inst_map.get_type(
                    short_address=short_address,
                    instance_number=address.InstanceNumber(instance_number)
                )
            else:
                instance_type = None
            if instance_type is None:
                # Since this message can't be handled, even though we know it
                # is some sort of event message, return an
                # 'AmbiguousInstanceType'
                return AmbiguousInstanceType(
                    short_address=short_address,
                    instance_number=instance_number,
                    data=data,
                )
        elif f[23] == 1 and f[22] == 0 and f[15] == 0:
            # "Device group", has device group and instance type. The event
            # information can be decoded without further context.
            instance_type = f[14:10]
            device_group = f[21:17]
        elif f[23] == 1 and f[22] == 0 and f[15] == 1:
            # "Instance", has instance type and instance number. The event
            # information can be decoded without further context.
            instance_type = f[21:17]
            instance_number = f[14:10]
        elif f[23] == 1 and f[22] == 1 and f[15] == 0:
            # "Instance group", has instance group and instance type. The event
            # information can be decoded without further context.
            instance_type = f[14:10]
            instance_group = f[21:17]
        else:
            # This message is not an event message
            return None

        instance_type_class = cls.get_instance_type_class(instance_type)
        if instance_type_class is not None:
            event_type = instance_type_class.from_event_data(data)
            if event_type is not None:
                return event_type(
                    short_address=short_address,
                    instance_number=instance_number,
                    instance_group=instance_group,
                    device_group=device_group,
                    data=data,
                )

        # Even though we know this is an event message of some sort, there
        # seemingly isn't the code to handle it
        return UnknownEvent(
            instance_type=instance_type,
            short_address=short_address,
            instance_number=instance_number,
            instance_group=instance_group,
            device_group=device_group,
            data=data,
        )

    def __str__(self) -> str:
        return self.__repr__()

    def __repr__(self) -> str:
        rep_str = f"{self.__class__.__name__}("
        if self.short_address:
            rep_str += f"short_address={self.short_address.address}, "
        if self.instance_number is not None:
            rep_str += f"instance_number={self.instance_number}, "
        if self.instance_group is not None:
            rep_str += f"instance_group={self.instance_group}, "
        if self.device_group is not None:
            rep_str += f"device_group={self.device_group}, "
        if self.event_data is not None:
            rep_str += f"data={self.event_data}, "
        # Remove the final ", " characters
        rep_str = rep_str[:-2]
        rep_str += ")"

        return rep_str


class UnknownEvent(_Event):
    """
    A message known to be an "event", but with no specific implementation
    in this library
    """

    def __init__(self, instance_type: int = 0, **kwargs: Any) -> None:
        self._instance_type = instance_type
        super().__init__(**kwargs)

    def _set_event_data(self, set_data: Optional[int],
                        set_frame: frame.Frame) -> None:
        """
        Even though the event information can't be decoded because the
        event type is not understood, the information can still be stored into
        the frame
        """
        if set_data is not None:
            self._unhandled_data = set_data
            set_frame[9:0] = set_data

    @property
    def event_data(self) -> int:
        return self._unhandled_data

    @classmethod
    def from_frame(cls, f: frame.ForwardFrame, devicetype: Optional[int] = None,
                   dev_inst_map: Optional[command.DITM] = None) -> None:
        return


class AmbiguousInstanceType(_Event):
    """
    A message which is known to be an "event" using the "Device/Instance"
    scheme, but the mapping from device and instance to a concrete instance
    type has not previously been defined. When this happens the event
    information cannot be decoded at all, because the meaning of the event
    information depends on the instance type.

    Mappings of device/instance to event types can be set up using a
    `device_instance_map.add_type()` call, or use the sequence
    `DiscoverInstanceTypes()`.
    """

    def __init__(self, **kwargs: Any) -> None:
        short_address = kwargs.pop("short_address")
        if short_address is None:
            raise ValueError(
                "'short_address' is required for AmbiguousInstanceType"
            )
        instance_number = kwargs.pop("instance_number")
        if instance_number is None:
            raise ValueError(
                "'instance_number' is required for AmbiguousInstanceType"
            )
        data = kwargs.pop("data", None)
        self._unhandled_data: Optional[int] = None
        super().__init__(
            short_address=short_address,
            instance_number=instance_number,
            data=data,
        )

    @classmethod
    def from_event_data(cls, event_data: int) -> type[_Event]:
        return cls

    def _set_event_data(self, set_data: Optional[int],
                        set_frame: frame.Frame) -> None:
        """
        Even though the event information can't be decoded because the
        instance type is not known, the information can still be stored into
        the frame
        """
        if set_data is not None:
            self._unhandled_data = set_data
            set_frame[9:0] = set_data

    @property
    def event_data(self) -> Optional[int]:
        return self._unhandled_data

    def retry_decode(
        self, dev_inst_map: command.DITM
    ) -> Optional[_Event]:
        """
        Tries to decode this ambiguous instance message, using the additional
        information contained in the provided DeviceInstanceTypeMapper
        object. This might make it possible to decipher this event message
        into a specific instance event.

        :param dev_inst_map: A relevant DeviceInstanceTypeMapper object to
        use, e.g. previously created through scanning and querying devices on
        the same DALI bus
        :return: If the event could be deciphered specifically through the
        additional information then a new event object will be returned,
        otherwise None
        """
        retried = _Event.from_frame(
            self.frame, devicetype=self.devicetype, dev_inst_map=dev_inst_map
        )
        if not isinstance(retried, AmbiguousInstanceType):
            return retried
        return None
