"""Commands for firmware transfer, carried in 32-bit forward frames.

Firmware transfer is specified in IEC 62386-105, which this module
implements against the Ed.2 FDIS (2024).  It uses the 32-bit forward
frame of IEC 62386-101:2022 section 7.4.3, rather than the 16-bit
frames of part 102 or the 24-bit frames of part 103.

There are two frame layouts, both given in part 105 Table 1:

 * standard commands, laid out as

       address  0xfb  opcode  0x00

   where the address byte is a dali.address short address or
   broadcast.  These are the commands of Table 6;

 * data transfer commands, which use the address byte to identify
   themselves - 0xcb for BeginBlock and 0xbd for TransferBlockData -
   and carry 24 bits of payload in the remaining three bytes.  These
   are the commands of Table 7, and they are not addressed to a
   particular bus unit.

Addressing
----------

Part 105 Table 1 encodes the address byte, in bits 31 down to 24, as:

    addressing method       bits 31..24   dali.address classes
    ----------------------  ------------  --------------------
    short addressing        0AAAAAAx      {Gear,Device}Short
    broadcast unaddressed   1111110x      {Gear,Device}BroadcastUnaddressed
    broadcast               1111111x      {Gear,Device}Broadcast

All other address byte values are reserved, apart from the two data
transfer commands above.  There is no group addressing.

Bit 24, shown as "x", selects the address space: 0 is control gear
and 1 is control devices.  Section 9.2 requires a bus unit to discard
a short, broadcast or broadcast-unaddressed command whose bit 24 does
not match its own type, so firmware transfer is addressed to control
gear or to control devices in just the same way as the 16-bit and
24-bit frames are - which is why the ordinary GearAddress and
DeviceAddress classes serve here too, rather than a separate family.

Two consequences are worth stating, because they are easy to get
wrong:

 * A firmware transfer short address is not a separate address space.
   Nothing in the part 105 command set assigns, programs or queries
   one: there is no counterpart to the part 102 SetShortAddress and
   QueryShortAddress, or to their part 103 equivalents.  A bus unit
   has a firmware transfer short address only because it already has
   a short address, from part 102 commissioning if it is control gear
   or part 103 commissioning if it is a control device.  GearShort(3)
   means the same unit here as it does in a 16-bit frame.

 * Control gear A3 and control device A3 are not the same unit,
   because the two short
   address spaces are separate - but they may well be the same *bus
   unit*.  Section 4.2 says that a bus unit may contain several
   logical units, that starting a firmware update on a bus unit
   affects all of them, and that the part 105 variables of Table 5
   are shared between them.  So a product that presents both control
   gear and a control device is updated once, through either address
   space, not twice.

Naming
------

Each class is named after the command it sends, with the standard's
abbreviations spelled out: QUERY FW TRANSFER VERSION becomes
QueryFirmwareTransferVersion.  The command each one sends is named in
its docstring, along with the section of part 105 that defines it.

No command in Table 6 or Table 7 is marked "send twice", so every
command in this module has sendtwice = False.
"""

from __future__ import annotations

from typing import Optional

from dali import address, command, frame


# Bits 23:16 of every addressed firmware transfer command
_MARKER_BYTE = 0xFB


def check_destination(destination: address.Address) -> address.Address:
    """Check that a valid firmware transfer destination was supplied

    Accepts the short address and broadcast addresses of
    dali.address, for either address space, and returns the address.

    Group addressing is rejected: part 105 Table 1 defines no group
    address.

    A bare integer is deliberately not accepted.  Bit 24 of the frame
    selects the control gear or control device address space, so a
    short address on its own does not say which unit is meant; the
    caller has to choose GearShort or DeviceShort.
    """
    if isinstance(destination, (address.GearGroup, address.DeviceGroup)):
        raise ValueError(
            'firmware transfer has no group addressing: part 105 '
            'Table 1 defines no group address')
    if isinstance(destination, (address.GearAddress, address.DeviceAddress)):
        return destination
    if isinstance(destination, int):
        raise ValueError(
            'destination must say which address space it is in: use '
            'dali.address.GearShort or DeviceShort rather than a bare '
            'integer')
    raise ValueError('destination must be a dali.address.GearAddress '
                     'or dali.address.DeviceAddress object')


class _FirmwareCommand(command.Command):
    """A command for firmware transfer, in a 32-bit forward frame."""

    _framesize = 32
    _firmwarecommands: list[type[_FirmwareCommand]] = []

    def __init_subclass__(cls) -> None:
        super().__init_subclass__()
        # Only the category classes dispatch; their own subclasses are
        # reached through the category's from_frame()
        if _FirmwareCommand in cls.__bases__:
            cls._firmwarecommands.append(cls)

    @classmethod
    def from_frame(cls, f: frame.ForwardFrame,
                   devicetype: Optional[int] = None,
                   dev_inst_map: Optional[command.DITM] = None
                   ) -> Optional[_FirmwareCommand]:
        for fc in cls._firmwarecommands:
            r = fc.from_frame(f)
            if r:
                return r
        return UnknownFirmwareCommand(f)

    _check_destination = staticmethod(check_destination)


class UnknownFirmwareCommand(_FirmwareCommand):
    """A 32-bit forward frame we do not recognise as a firmware command"""

    @classmethod
    def from_frame(cls, f: frame.ForwardFrame,
                   devicetype: Optional[int] = None,
                   dev_inst_map: Optional[command.DITM] = None
                   ) -> Optional[_FirmwareCommand]:
        return None


class _AddressedFirmwareCommand(_FirmwareCommand):
    """A standard firmware transfer command, from part 105 Table 6.

    The frame is "address 0xfb opcode 0x00", where the address byte
    selects one or more bus units in one of the two address spaces.
    """

    _opcode: Optional[int] = None
    _opcodes: dict[int, type[_AddressedFirmwareCommand]] = {}

    def __init__(self, device: address.Address) -> None:
        if self._opcode is None:
            raise NotImplementedError

        self.destination = self._check_destination(device)

        f = frame.ForwardFrame(32, (_MARKER_BYTE << 16) | (self._opcode << 8))
        self.destination.add_to_frame(f)

        super().__init__(f)

    def __init_subclass__(cls) -> None:
        super().__init_subclass__()
        if cls._opcode is not None:
            cls._opcodes[cls._opcode] = cls

    @classmethod
    def from_frame(cls, f: frame.ForwardFrame,
                   devicetype: Optional[int] = None,
                   dev_inst_map: Optional[command.DITM] = None
                   ) -> Optional[_FirmwareCommand]:
        if f[23:16] != _MARKER_BYTE or f[7:0] != 0x00:
            return None

        addr = address.from_frame(f)
        if not isinstance(addr, (address.GearAddress, address.DeviceAddress)):
            return None

        cc = cls._opcodes.get(f[15:8])
        if not cc:
            return UnknownFirmwareCommand(f)

        return cc(addr)

    def __str__(self) -> str:
        return "%s(%s)" % (self.__class__.__name__, self.destination)


class _SpecialFirmwareCommand(_FirmwareCommand):
    """A data transfer command, from part 105 Table 7.

    The address byte identifies the command - 0xcb or 0xbd - and the
    remaining 24 bits are payload.  These commands are not addressed
    to a particular bus unit, and so reach both address spaces: every
    bus unit with the firmware update process enabled receives them.
    """

    _addrbyte: Optional[int] = None
    _addrbytes: dict[int, type[_SpecialFirmwareCommand]] = {}

    def __init__(self, data: int) -> None:
        if self._addrbyte is None:
            raise NotImplementedError
        if not isinstance(data, int):
            raise ValueError("data must be an integer")
        if data < 0 or data > 0xFFFFFF:
            raise ValueError("data must be in the range 0..0xffffff")

        self.data = data

        super().__init__(
            frame.ForwardFrame(32, (self._addrbyte << 24) | data))

    def __init_subclass__(cls) -> None:
        super().__init_subclass__()
        if cls._addrbyte is not None:
            cls._addrbytes[cls._addrbyte] = cls

    @classmethod
    def from_frame(cls, f: frame.ForwardFrame,
                   devicetype: Optional[int] = None,
                   dev_inst_map: Optional[command.DITM] = None
                   ) -> Optional[_FirmwareCommand]:
        cc = cls._addrbytes.get(f[31:24])
        if not cc:
            return None
        return cc(f[23:0])

    def __str__(self) -> str:
        return "%s(0x%06x)" % (self.__class__.__name__, self.data)


###############################################################################
# Standard commands (part 105 Table 6)
###############################################################################


class StartFirmwareTransfer(_AddressedFirmwareCommand):
    """START FW TRANSFER - enable the firmware update process

    Part 105 section 11.3.2.  The bus unit puts itself into the
    update process, clears its record of which session is in progress
    and answers YES, and must be able to take firmware data within
    half a second.

    It is ignored if the update process is already running, and also
    by a unit that reports an integrated bus power supply which the
    update will switch off (feature bit 1) while that supply is still
    enabled - a lock-out so that a tool cannot cut the bus power out
    from under itself.  A manufacturer may define further conditions
    under which it is ignored, and has to document them; the standard
    offers an emergency converter running on battery, or a unit in a
    failure state, as examples.

    Addressing it to a broadcast starts several units together, which
    is how more than one unit is updated at a time (9.7.1).
    """

    _opcode = 0x00
    response = command.YesNoResponse


class RestartFirmware(_AddressedFirmwareCommand):
    """RESTART FW - restart firmware execution

    Part 105 section 11.3.3.  Ignored unless a restart has been armed
    by EnableRestart and no update is in progress; it consumes that
    permission, so EnableRestart is needed again before another
    restart.

    The answer reports what is about to run rather than success: NO
    means the firmware meets part 102 or part 103, YES means it does
    not - a bare bootloader, for instance, which is what a unit is
    left running if it has no other valid image.  The unit then
    restarts and must be answering frames again within two minutes.
    What it restarts into may be the newly transferred image, the
    previous one, or a bootloader, depending on how far the update
    got.

    Some bus units restart by themselves at FINISH FW UPDATE; others
    do not restart until this command.
    """

    _opcode = 0x01
    response = command.YesNoResponse


class EnableRestart(_AddressedFirmwareCommand):
    """ENABLE RESTART - permit a subsequent RESTART FW

    Part 105 section 11.3.4.  Arms the restart permission that
    RestartFirmware requires and then consumes.  Ignored while the
    update process is running, so it is sent after the transfer has
    finished rather than during it.
    """

    _opcode = 0x02


class FinishFirmwareUpdate(_AddressedFirmwareCommand):
    """FINISH FW UPDATE - end the firmware update process

    Part 105 section 11.3.5.  Ignored unless an update is in
    progress.  The answer is inverted from the usual sense: NO means
    the image was complete and accepted - every block of the count
    declared in block 0 arrived, the last one was the length it said
    it was, and any manufacturer condition was met - and the unit has
    left the update process with a restart armed.  YES means at least
    one of those was not satisfied, so the update did not complete.

    A unit with room for only one image may restart here of its own
    accord, having run a bootloader for the duration of the transfer.
    """

    _opcode = 0x03
    response = command.YesNoResponse


class CancelFirmwareUpdate(_AddressedFirmwareCommand):
    """CANCEL FW UPDATE - abandon the firmware update process

    Part 105 sections 9.7.2.3 and 11.3.6.  Ignored unless an update
    is in progress.  Block progress is reset either way.

    Whether it ends the update depends on the unit: one that sets
    feature bit 0 can be cancelled at any point, and a unit that has
    not yet accepted a block 0 can always be cancelled.  Otherwise
    the update process stays enabled and the only way on is to send
    block 0 again.  Where it does take effect the unit discards what
    was transferred and returns to normal operation, which it is
    allowed to do by restarting.
    """

    _opcode = 0x04


class QueryFirmwareUpdateFeaturesResponse(command.BitmapResponse):
    """The firmware update feature set of part 105 Table 2

    Bit 0, "cancel supported", is set when CancelFirmwareUpdate ends
    the update at any point.  When it is clear, the update can still
    be cancelled until a block 0 has been accepted, but not after.

    Bit 1, "bus power supply disabled during update", is set when the
    unit has an integrated bus power supply that it switches off for
    the duration of the update, leaving the updating tool to power
    the bus itself.  When it is clear, the unit either has no
    integrated supply or leaves its state alone throughout.

    Bits 2 to 7 are reserved, and so are not named in bits.
    """

    bits = ["cancel supported",
            "bus power supply disabled during update"]


class QueryFirmwareUpdateFeatures(_AddressedFirmwareCommand):
    """QUERY FW UPDATE FEATURES - the unit's firmware update features

    Part 105 sections 9.6 and 11.4.1.  The answer is the bit map of
    Table 2, described in QueryFirmwareUpdateFeaturesResponse.

    It is ignored while an update is in progress, so this is a query
    to ask before starting rather than during.  A unit that answers
    nothing either does not implement firmware transfer or is already
    being updated.
    """

    _opcode = 0x05
    response = QueryFirmwareUpdateFeaturesResponse


class QueryFirmwareRestartEnabled(_AddressedFirmwareCommand):
    """QUERY FW RESTART ENABLED - has a restart been enabled?

    Part 105 section 11.4.2.  YES means a restart is armed, whether
    by EnableRestart or by a successful FinishFirmwareUpdate.  It is
    ignored while an update is in progress, so an absent answer here
    does not distinguish "no restart armed" from "still updating".
    """

    _opcode = 0x06
    response = command.YesNoResponse


class QueryFirmwareUpdateReceiverReady(_AddressedFirmwareCommand):
    """QUERY FW UPDATE RECEIVER READY - ready for the next block?

    Part 105 section 11.4.3.  Ignored unless an update is in
    progress, so a unit that is not updating stays silent; that makes
    this query a way of finding units left part-way through an update
    as well as a way of pacing one.

    A bus unit may need time to erase flash or write firmware data
    after each complete block, and this is how a tool tells when it
    may continue.  "Ready" includes the state after the last block
    has been written.
    """

    _opcode = 0x07
    response = command.YesNoResponse


class QueryBlockIncompleteOrFault(_AddressedFirmwareCommand):
    """QUERY BLOCK INCOMPLETE OR FAULT - was the last block good?

    Part 105 section 11.4.4.  Answers "NO" - that is, does not answer
    at all - when the block is complete and sound.  Otherwise it
    answers YES if every logical unit's short address is MASK, and
    otherwise the short address of the first addressed logical unit,
    as "0AAAAAA1".

    YesNoResponse reads any answer as True, which is the right
    reading: all of those answers mean the block was incomplete or
    faulty.  Response.raw_value gives the backward frame if the
    answering short address is wanted.

    Note that an answer does not necessarily indicate a fault: it
    also indicates that a block transfer is incomplete, so send it at
    the end of each complete block transfer, for blocks 1 and above.
    """

    _opcode = 0x08
    response = command.YesNoResponse


class QueryFirmwareTransferVersion(_AddressedFirmwareCommand):
    """QUERY FW TRANSFER VERSION - the block data format version

    Part 105 sections 9.7.4 and 11.4.5.  The answer is 1 for this
    edition of the standard, and will go up if the layout of block
    data changes, so a tool can check it knows how to build an image
    for this unit before starting.  Unlike the other queries here it
    has no discard condition, so it answers whether or not an update
    is running.
    """

    _opcode = 0x09
    response = command.NumericResponse


class QueryBlock0Accepted(_AddressedFirmwareCommand):
    """QUERY BLOCK 0 ACCEPTED - was the information block accepted?

    Part 105 sections 9.7.2.1 and 11.4.6.  YES means block 0 was
    accepted and the unit is ready for further block data.  A busy
    unit - erasing flash, for instance - may not answer at all even
    though block 0 was accepted.
    """

    _opcode = 0x0A
    response = command.YesNoResponse


###############################################################################
# Data transfer commands (part 105 Table 7)
###############################################################################


class BeginBlock(_SpecialFirmwareCommand):
    """BEGIN BLOCK (data h, data m, data l) - start a numbered block

    Part 105 sections 9.7.2 and 11.5.2.  The 24-bit payload is the
    block number, which must be 0, the current block, or the one
    after it - so a block may be restarted, but blocks cannot be
    skipped or sent out of order.  Moving on to the next block is
    refused if the current one is short of its declared size or was
    not sound, and a number beyond the total declared in block 0 is
    refused outright; the command is then ignored and the unit stays
    where it was.

    Otherwise the unit sets its current block to this number, rewinds
    its position within the block to the start, and marks the block
    incomplete until the data arrives.  The 24-bit number allows for
    a little over sixteen million blocks.
    """

    _addrbyte = 0xCB


class TransferBlockData(_SpecialFirmwareCommand):
    """TRANSFER BLOCK DATA (data h, data m, data l) - three payload bytes

    Part 105 sections 9.7.2 and 11.5.3.  The three bytes are appended
    to the current block in the order high, middle, low.  Anything
    past the declared block size is dropped, and data arriving when
    the block is already full marks it incomplete - which is how a
    tool learns it has sent too much.

    When the block fills, the unit checks it: block 0 against its own
    CRC, later blocks against the session key set by block 0, their
    own block number, and both CRCs.  Only if all of that holds is
    the block marked complete.

    The unit may stop listening while it programs - up to 300 ms for
    an ordinary block, but as much as two minutes after block 0,
    which is when flash is erased.  QueryFirmwareUpdateReceiverReady
    is the way to wait this out.
    """

    _addrbyte = 0xBD
