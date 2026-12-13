"""
Sequence for simplifying certain interactions with 24-bit DALI devices
"""
from __future__ import annotations

from typing import Optional, Literal, Iterable
import inspect
import warnings

from dali.frame import BackwardFrameError
from dali.address import DeviceBroadcast, DeviceShort, \
    InstanceNumber, InstanceType
from dali.device.general import (
    DTR0,
    DTR1,
    DTR2,
    Compare,
    EventScheme,
    Initialise,
    InstanceEventFilter,
    ProgramShortAddress,
    QueryDeviceStatus,
    QueryResolution,
    QueryInputValue,
    QueryInputValueLatch,
    QueryEventFilterH,
    QueryEventFilterL,
    QueryEventFilterM,
    QueryEventScheme,
    QueryEventSchemeResponse,
    QueryNumberOfInstances,
    QueryInstanceEnabled,
    QueryInstanceType,
    Randomise,
    SearchAddrH,
    SearchAddrL,
    SearchAddrM,
    SetEventFilter,
    SetEventScheme,
    SetShortAddress,
    StartQuiescentMode,
    StopQuiescentMode,
    Terminate,
    VerifyShortAddress,
    Withdraw,
)
from dali.exceptions import DALISequenceError, ProgramShortAddressFailure
from dali.sequences import progress, sleep, DALISequence
from dali.command import DITM


def SetEventSchemes(
    device: DeviceShort,
    instance: InstanceNumber,
    scheme: EventScheme,
) -> DALISequence[QueryEventSchemeResponse]:
    """
    A generator sequence to set the event scheme of a device instance. Use
    with an appropriate DALI driver instance, through the `run_sequence()`
    method.

    Returns the event scheme that the target instance actually set.

    Example:
    ```
    await driver.send(
        SetEventSchemes(
            device=address.DeviceShort(1),
            instance=address.InstanceNumber(2),
            scheme=EventScheme.device_instance,
        )
    )
    ```
    """
    # The scheme should be a member of EventScheme, but an int does work just
    # fine, so allow it
    pos = int(scheme)
    # Check that 'scheme' is actually an EventScheme member, will raise a
    # ValueError if not
    EventScheme(pos)

    yield DTR0(pos)

    yield SetEventScheme(device=device, instance=instance)

    rsp = yield QueryEventScheme(device=device, instance=instance)
    assert isinstance(rsp, QueryEventScheme.response)
    return rsp


def SetEventFilters(
        device: DeviceShort,
        instance: InstanceNumber,
        filter_value: InstanceEventFilter,
) -> DALISequence[InstanceEventFilter]:
    """A sequence to set the event filters of a device instance.

    Returns the event filters that the target device actually set, or
    raises MissingResponse or ResponseError if the event filters could
    not be read from the device.

    Example:
    ```
    from dali import address
    from dali.device.pushbutton import InstanceEventFilter as filter_pb

    await driver.send(
        SetEventFilters(
            device=address.DeviceShort(1),
            instance=address.InstanceNumber(2),
            filter_value=filter_pb.short_press | filter_pb.double_press,
        )
    )
    ```

    """
    if not isinstance(filter_value, InstanceEventFilter):
        raise TypeError(
            f"'filter_value' must be an InstanceEventFilter, not "
            f"{type(filter_value)}"
        )

    uses_dtr1 = filter_value.dali_width() > 8
    uses_dtr2 = filter_value.dali_width() > 16

    # The values in InstanceEventFilter are already mapped out to the
    # corresponding bits, through the inheritance from IntFlag
    lo, md, hi = filter_value.to_bytes(3, "little")

    # Set the various values into the DTRs
    yield DTR0(lo)
    if uses_dtr1:
        yield DTR1(md)
    if uses_dtr2:
        yield DTR2(hi)
        # Set the filters
    yield SetEventFilter(device=device, instance=instance)

    # Read back the values that were set

    # If any of the values are missing or invalid, accessing rsp.value
    # will raise a MissingResponse or ResponseError exception; we
    # allow this to exit the sequence.
    rsp = yield QueryEventFilterL(device=device, instance=instance)
    assert isinstance(rsp, QueryEventFilterL.response)
    lo = rsp.value
    if uses_dtr1:
        rsp = yield QueryEventFilterM(device=device, instance=instance)
        assert isinstance(rsp, QueryEventFilterM.response)
        md = rsp.value
    if uses_dtr2:
        rsp = yield QueryEventFilterH(device=device, instance=instance)
        assert isinstance(rsp, QueryEventFilterH.response)
        hi = rsp.value

    return filter_value.__class__(int.from_bytes((lo, md, hi), "little"))


def QueryEventFilters(
    device: DeviceShort,
    instance: InstanceNumber,
    filter_type: type[InstanceEventFilter],
) -> DALISequence[InstanceEventFilter]:
    """A sequence to query the event filters of a device instance.

    Returns the event filters used by the target device.

    :param device: A DeviceShort address to target
    :param instance: An InstanceNumber to target
    :param filter_type: An InstanceEventFilter type to use, e.g.
    `dali.device.pushbutton.InstanceEventFilter`
    :return: A generator function, to use with e.g. `driver.run_sequence()`

    Example:
    ```
    from dali import address
    from dali.device import pushbutton

    await driver.send(
        QueryEventFilters(
            device=address.DeviceShort(1),
            instance=address.InstanceNumber(2),
            filter_type=pushbutton,
        )
    )
    ```

    """
    # Deprecated support for passing a module as filter_type
    if inspect.ismodule(filter_type):
        if hasattr(filter_type, "InstanceEventFilter"):
            warnings.warn("Passing a module as filter_type is no longer supported; "
                          "pass the InstanceEventFilter instead", DeprecationWarning,
                          stacklevel=2)
            filter_type = getattr(filter_type, "InstanceEventFilter")
        else:
            raise TypeError(
                "If 'filter_type' is a module, it must have an "
                "InstanceEventFilter attribute")

    if not issubclass(filter_type, InstanceEventFilter):
        raise TypeError("'filter_type' must be an InstanceEventFilter subclass")

    lo = 0
    md = 0
    hi = 0

    rsp = yield QueryEventFilterL(device=device, instance=instance)
    assert isinstance(rsp, QueryEventFilterL.response)
    lo = rsp.value
    if filter_type.dali_width() > 8:
        rsp = yield QueryEventFilterM(device=device, instance=instance)
        assert isinstance(rsp, QueryEventFilterM.response)
        md = rsp.value
    if filter_type.dali_width() > 16:
        rsp = yield QueryEventFilterH(device=device, instance=instance)
        assert isinstance(rsp, QueryEventFilterH.response)
        hi = rsp.value

    return filter_type(int.from_bytes((lo, md, hi), "little"))


def query_input_value(
    device: DeviceShort,
    instance: InstanceNumber,
    resolution: Optional[int] = None
) -> DALISequence[int]:
    """
    A sequence to retrieve full sensor value from a part-103 control device.

    :param device: A DeviceShort address to target
    :param instance: An InstanceNumber to target
    :param resolution: Number of valid bits that the device provides
    """
    if resolution is None:
        rsp = yield QueryResolution(device, instance)
        assert isinstance(rsp, QueryResolution.response)
        if not rsp.valid:
            raise DALISequenceError("query_input_value: QueryResolution failed")
        resolution = rsp.value

    rsp = yield QueryInputValue(device, instance)
    assert isinstance(rsp, QueryInputValue.response)
    if not rsp.valid:
        raise DALISequenceError("query_input_value: QueryInputValue failed")
    value = rsp.value
    while resolution > 8:
        resolution -= 8
        value <<= 8
        rsp = yield QueryInputValueLatch(device, instance)
        assert isinstance(rsp, QueryInputValueLatch.response)
        if not rsp.valid:
            raise DALISequenceError("query_input_value: QueryInputValueLatch failed")
        if rsp.value is None:
            raise DALISequenceError("query_input_value: QueryInputValueLatch unexpectedly returned NO")
        value += rsp.value

    if resolution > 0:
        # Strip the repeated trailing bytes as per IEC 62386-103:2014, part 9.7.2
        value >>= 8 - resolution

    return value


def _find_next(
    low: int, high: int
) -> DALISequence[Optional[Literal["clash"] | int]]:
    """Binary search the 24-bit random address space for a responding device.

    Returns the random address of the device with the lowest address in the
    ``low..high`` range, ``"clash"`` if two devices share the current address,
    or ``None`` if no device answers in the range.
    """
    yield SearchAddrH((high >> 16) & 0xFF)
    yield SearchAddrM((high >> 8) & 0xFF)
    yield SearchAddrL(high & 0xFF)

    r = yield Compare()
    assert isinstance(r, Compare.response)

    if low == high:
        if r.value is True:
            return "clash" if r.raw_value and r.raw_value.error else low
        return None

    if r.value is True:
        midpoint = (low + high) // 2
        res = yield from _find_next(low, midpoint)
        if res is not None:
            return res
        return (yield from _find_next(midpoint + 1, high))

    return None


def Commissioning(
    available_addresses: Optional[Iterable[int]] = None,
    readdress: bool = False,
    dry_run: bool = False,
) -> DALISequence[list[DeviceShort]]:
    """Assign short addresses to 24-bit (part 103) control devices.

    This mirrors :func:`dali.sequences.Commissioning` for control gear, using
    the part 103 addressing commands. Use with an appropriate DALI driver
    instance, through its ``run_sequence()`` method.

    The bus is placed in quiescent mode for the duration so that spontaneous
    event messages do not collide with the addressing backward frames.

    :param available_addresses: If passed, only these short addresses will be
        assigned; otherwise all 64 short addresses are considered available.
    :param readdress: If set, all existing short addresses are cleared first
        and every device is readdressed; otherwise only devices that are
        currently unaddressed are assigned a short address.
    :param dry_run: If set, no short addresses are actually programmed. Useful
        for testing the search without altering the bus.
    :return: The list of short addresses in use after the sequence completes.
    """
    used_addresses: list[DeviceShort] = []
    if available_addresses is None:
        available_addresses = list(range(64))
    else:
        available_addresses = list(available_addresses)

    if readdress:
        if dry_run:
            yield progress(
                message="dry_run is set: not deleting existing short addresses"
            )
        else:
            yield DTR0(255)
            yield SetShortAddress(DeviceBroadcast())
    else:
        # Devices that already have a short address answer QueryDeviceStatus at
        # that address, so those addresses are considered already in use.
        for a in list(available_addresses):
            in_use = yield QueryDeviceStatus(DeviceShort(a))
            assert isinstance(in_use, QueryDeviceStatus.response)
            if in_use.valid:
                available_addresses.remove(a)
                used_addresses.append(DeviceShort(a))
        yield progress(message=f"Available addresses: {available_addresses}")

    yield Terminate()
    yield StartQuiescentMode(DeviceBroadcast())
    yield Initialise(broadcast=True if readdress else False)

    # A verify failure must still leave the bus addressable, so the error is
    # recorded and raised only after quiescent mode has been exited below;
    # yielding during exception unwinding is unsafe because the sequence runner
    # closes the generator via GeneratorExit on failure.
    failed_address: Optional[int] = None
    finished = False
    # Loop to cope with multiple devices picking the same random search
    # address; when that clash is detected we re-randomise and begin again.
    # Devices that already received addresses are unaffected.
    while not finished:
        yield Randomise()
        # Randomise can take up to 200ms to settle.
        yield sleep(0.2)

        low: Optional[int] = 0
        high = 0xFFFFFF

        while low is not None:
            yield progress(completed=low, size=high)
            new_low = yield from _find_next(low, high)
            if new_low == "clash":
                yield progress(message="Multiple ballasts picked the same "
                               "random address; restarting")
                break
            elif new_low is None:
                low = None
                finished = True
                break
            else:
                low = new_low
            yield progress(message=f"Device found at address {low:#x}")
            if available_addresses:
                new_addr = available_addresses.pop(0)
                if dry_run:
                    yield progress(
                        message="Not programming short address "
                        f"{new_addr} because dry_run is set"
                    )
                else:
                    yield progress(
                        message=f"Programming short address {new_addr}"
                    )
                    yield ProgramShortAddress(new_addr)
                    r = yield VerifyShortAddress(new_addr)
                    assert isinstance(r, VerifyShortAddress.response)
                    if r.value is not True:
                        failed_address = new_addr
                        finished = True
                        break
                    used_addresses.append(DeviceShort(new_addr))
            else:
                yield progress(
                    message="Device found but no short addresses left"
                )
            yield Withdraw()
            if low < high:
                low = low + 1
            else:
                low = None
                finished = True

    yield Terminate()
    yield StopQuiescentMode(DeviceBroadcast())

    if failed_address is not None:
        raise ProgramShortAddressFailure(failed_address)

    yield progress(message="Addressing complete")
    return used_addresses


def AutodiscoverDITM(
        addresses: int | tuple[int, int] | Iterable[int] = (0, 63),
        quiescent_settle: float = 0.2,
        status_attempts: int = 3,
) -> DALISequence[DITM]:
    """Retrieve device instance types from a bus

    A sequence to scan a DALI bus for control device instances,
    and query their types. This information is returned as a dictionary
    of (short address, instance number) -> instance type

    This dictionary can be passed to Command.from_frame for use in
    decoding "Device/Instance" event messages.

    :param addresses: Optional specifier of which addresses to
    scan. Can either be a single int, in which case all addresses from
    zero to that value will be scanned; or can be a tuple in the form
    (start, end), in which case all addresses between the provided
    values will be scanned; or finally can be an iterable of ints in
    which case each address, in the iterator will be scanned.

    :param quiescent_settle: Seconds to wait after entering quiescent
    mode before probing, so an event frame already in flight does not
    corrupt the first address probe.

    :param status_attempts: How many times to probe an address whose
    status reply collides with a spontaneous event before treating it
    as empty.
    """
    ditm: DITM = {}

    # Use quiescent mode to reduce bus contention from input devices
    yield StartQuiescentMode(DeviceBroadcast())

    # Quiescent mode is not instant and an input device may already have an
    # event frame in flight. Let the bus settle so the first probe is not
    # corrupted by a colliding backward frame, which would otherwise make a
    # present device look absent.
    if quiescent_settle:
        yield sleep(quiescent_settle)

    if isinstance(addresses, int):
        addresses = (n for n in range(0, addresses))
    elif isinstance(addresses, tuple) and len(addresses) == 2:
        addresses = (n for n in range(addresses[0], addresses[1] + 1))

    for addr_int in addresses:
        addr = DeviceShort(addr_int)

        # Check that the device exists and responds. A framing
        # error means a device answered but its backward frame
        # collided with a spontaneous event, so retry; a missing
        # response means the address is empty, so stop probing it
        # immediately.
        for _attempt in range(status_attempts):
            rsp = yield QueryDeviceStatus(device=addr)
            assert isinstance(rsp, QueryDeviceStatus.response)
            if rsp.valid:
                break
            if not isinstance(getattr(rsp, "raw_value", None),
                              BackwardFrameError):
                break
        assert isinstance(rsp, QueryDeviceStatus.response)
        if not rsp.valid:
            continue
        # Make sure the status is OK
        if rsp.short_address_is_mask \
           or rsp.reset_state:
            continue

        # Find out how many instances the device has
        rsp = yield QueryNumberOfInstances(device=addr)
        assert isinstance(rsp, QueryNumberOfInstances.response)
        if not rsp.valid:
            continue
        # Instance numbers are 0..31 (IEC 62386-103), so a device can have
        # at most 32 instances. Cap the count defensively: a device
        # reporting more, or a value corrupted by a colliding event frame,
        # would otherwise build an out-of-range InstanceNumber and abort the
        # whole scan. Non-existent instances are skipped when they do not
        # respond to QueryInstanceEnabled below.
        num_inst = min(rsp.value, 32)

        # For each instance, check it is enabled and then query the type
        for inst_int in range(num_inst):
            inst = InstanceNumber(inst_int)
            rsp = yield QueryInstanceEnabled(device=addr, instance=inst)
            assert isinstance(rsp, QueryInstanceEnabled.response)
            if not rsp.valid:
                continue
            if not rsp.value:
                # Skip if not enabled
                continue
            rsp = yield QueryInstanceType(device=addr, instance=inst)
            assert isinstance(rsp, QueryInstanceType.response)
            if not rsp.valid:
                continue

            yield progress(
                message=f"A²{addr_int} I{inst_int} type: {rsp.value}"
            )

            # Add the type to the device/instance map
            ditm[(addr, inst)] = InstanceType(rsp.value)

    # End quiescent mode
    yield StopQuiescentMode(DeviceBroadcast())

    return ditm
