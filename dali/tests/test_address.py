import pytest
import typing
from dali import address, frame


def test_gearshort_range() -> None:
    address.GearShort(0)
    address.GearShort(63)
    with pytest.raises(ValueError):
        address.GearShort(-1)
    with pytest.raises(ValueError):
        address.GearShort(64)


def test_geargroup_range() -> None:
    address.GearGroup(0)
    address.GearGroup(15)
    with pytest.raises(ValueError):
        address.GearGroup(-1)
    with pytest.raises(ValueError):
        address.GearGroup(16)


def test_deviceshort_range() -> None:
    address.DeviceShort(0)
    address.DeviceShort(63)
    with pytest.raises(ValueError):
        address.DeviceShort(-1)
    with pytest.raises(ValueError):
        address.DeviceShort(64)


def test_devicegroup_range() -> None:
    address.DeviceGroup(0)
    address.DeviceGroup(31)
    with pytest.raises(ValueError):
        address.DeviceGroup(-1)
    with pytest.raises(ValueError):
        address.DeviceGroup(32)


def test_instance_ranges() -> None:
    address.InstanceNumber(0)
    address.InstanceNumber(31)
    with pytest.raises(ValueError):
        address.InstanceNumber(-1)
    with pytest.raises(ValueError):
        address.InstanceNumber(32)


# mypy will raise many comparison-overlap errors in this test, because
# it can see that comparing different types will always result in
# False. Suppress type checking errors in this test.
@typing.no_type_check
def test_address_equality() -> None:
    # Gear
    assert address.GearBroadcast() == address.GearBroadcast()
    assert address.GearBroadcastUnaddressed() \
        == address.GearBroadcastUnaddressed()
    assert address.GearBroadcast() != address.GearBroadcastUnaddressed()
    assert address.GearShort(0) == address.GearShort(0)
    assert address.GearShort(0) != address.GearShort(1)
    assert address.GearGroup(0) == address.GearGroup(0)
    assert address.GearGroup(0) != address.GearGroup(1)
    assert address.GearShort(0) != address.GearGroup(0)

    # Devices
    assert address.DeviceBroadcast() == address.DeviceBroadcast()
    assert address.DeviceBroadcastUnaddressed() \
        == address.DeviceBroadcastUnaddressed()
    assert address.DeviceBroadcast() != address.DeviceBroadcastUnaddressed()
    assert address.DeviceShort(0) == address.DeviceShort(0)
    assert address.DeviceShort(0) != address.DeviceShort(1)
    assert address.DeviceGroup(0) == address.DeviceGroup(0)
    assert address.DeviceGroup(0) != address.DeviceGroup(1)
    assert address.DeviceShort(0) != address.DeviceGroup(0)

    # Cross
    assert address.GearShort(0) != address.DeviceShort(0)
    assert address.GearGroup(0) != address.DeviceGroup(0)
    assert address.GearShort(0) != address.DeviceGroup(0)
    assert address.GearGroup(0) != address.DeviceShort(0)


@typing.no_type_check
def test_instance_equality() -> None:
    assert address.InstanceNumber(0) == address.InstanceNumber(0)
    assert address.InstanceNumber(0) != address.InstanceNumber(1)
    assert address.InstanceGroup(0) == address.InstanceGroup(0)
    assert address.InstanceGroup(0) != address.InstanceNumber(0)
    # InstanceType, FeatureInstanceNumber, FeatureInstanceGroup and
    # FeatureInstanceType are implemented the same way — not worth
    # testing separately, and the "cross" tests would be huge!
    assert address.InstanceBroadcast() == address.InstanceBroadcast()
    assert address.InstanceBroadcast() != address.FeatureInstanceBroadcast()


def test_address_hashability() -> None:
    s: set[address.Address] = set()

    s.add(address.GearBroadcast())
    s.add(address.GearBroadcastUnaddressed())
    s.add(address.GearBroadcast())
    s.add(address.GearBroadcastUnaddressed())
    s.add(address.GearShort(0))
    s.add(address.GearGroup(0))
    s.add(address.GearShort(1))
    s.add(address.GearGroup(1))
    s.add(address.GearShort(0))
    s.add(address.GearGroup(0))

    s.add(address.DeviceBroadcast())
    s.add(address.DeviceBroadcastUnaddressed())
    s.add(address.DeviceBroadcast())
    s.add(address.DeviceBroadcastUnaddressed())
    s.add(address.DeviceShort(0))
    s.add(address.DeviceGroup(0))
    s.add(address.DeviceShort(1))
    s.add(address.DeviceGroup(1))
    s.add(address.DeviceShort(0))
    s.add(address.DeviceGroup(0))

    assert len(s) == 12


def test_instance_hashability() -> None:
    s: set[address.Instance] = set()
    s.add(address.InstanceBroadcast())
    s.add(address.FeatureInstanceBroadcast())
    s.add(address.InstanceBroadcast())
    s.add(address.FeatureInstanceBroadcast())
    s.add(address.InstanceNumber(0))
    s.add(address.InstanceNumber(1))
    s.add(address.InstanceNumber(0))
    s.add(address.InstanceNumber(1))
    s.add(address.InstanceType(0))
    s.add(address.InstanceType(1))
    s.add(address.InstanceType(0))
    s.add(address.InstanceType(1))

    assert len(s) == 6


def test_value_assign_fails() -> None:
    gs = address.GearShort(0)
    with pytest.raises(AttributeError):
        gs.address = 1  # type: ignore[misc]
    gg = address.GearGroup(0)
    with pytest.raises(AttributeError):
        gg.group = 1  # type: ignore[misc]
    ds = address.DeviceShort(0)
    with pytest.raises(AttributeError):
        ds.address = 1  # type: ignore[misc]
    dg = address.DeviceGroup(0)
    with pytest.raises(AttributeError):
        dg.group = 1  # type: ignore[misc]
    it = address.InstanceType(0)
    with pytest.raises(AttributeError):
        it.value = 1  # type: ignore[misc]


def test_address_abc() -> None:
    with pytest.raises(TypeError):
        address.Address()  # type: ignore[abstract]
    with pytest.raises(TypeError):
        address.GearAddress()  # type: ignore[abstract]
    with pytest.raises(TypeError):
        address.DeviceAddress()  # type: ignore[abstract]


def test_address_slots() -> None:
    with pytest.raises(AttributeError):
        address.GearBroadcast().foo = 1  # type: ignore[attr-defined]
    with pytest.raises(AttributeError):
        address.DeviceBroadcast().foo = 1  # type: ignore[attr-defined]
    with pytest.raises(AttributeError):
        address.GearBroadcastUnaddressed().foo = 1  # type: ignore[attr-defined]
    with pytest.raises(AttributeError):
        address.DeviceBroadcastUnaddressed().foo = 1  # type: ignore[attr-defined]
    with pytest.raises(AttributeError):
        address.GearGroup(0).foo = 1  # type: ignore[attr-defined]
    with pytest.raises(AttributeError):
        address.DeviceGroup(0).foo = 1  # type: ignore[attr-defined]
    with pytest.raises(AttributeError):
        address.GearShort(0).foo = 1  # type: ignore[attr-defined]
    with pytest.raises(AttributeError):
        address.DeviceShort(0).foo = 1  # type: ignore[attr-defined]


def test_address_identity() -> None:
    assert address.GearBroadcast() is address.GearBroadcast()
    assert address.DeviceBroadcast() is address.DeviceBroadcast()
    assert address.GearBroadcastUnaddressed() \
        is address.GearBroadcastUnaddressed()
    assert address.DeviceBroadcastUnaddressed() \
        is address.DeviceBroadcastUnaddressed()
    for gg in range(16):
        assert address.GearGroup(gg) is address.GearGroup(gg)
    for dg in range(32):
        assert address.DeviceGroup(dg) is address.DeviceGroup(dg)
    for short in range(64):
        assert address.GearShort(short) is address.GearShort(short)
        assert address.DeviceShort(short) is address.DeviceShort(short)


def test_instance_roundtrip() -> None:
    seen: set[type[address.Instance]] = set()
    for ib in range(256):
        inst = address.instance_from_frame(frame.ForwardFrame(24, (1, ib, 0)))
        assert inst is not None
        seen.add(inst.__class__)
        test = frame.ForwardFrame(24)
        inst.add_to_frame(test)
        assert test[15:8] == ib
    assert len(seen) == 11


def test_instance_value() -> None:
    for num in range(32):
        assert address.InstanceType(num).value == num


def test_instance_identity() -> None:
    for num in range(32):
        assert address.InstanceNumber(num) is address.InstanceNumber(num)
        assert address.InstanceGroup(num) is address.InstanceGroup(num)
        assert address.InstanceType(num) is address.InstanceType(num)
        assert address.FeatureInstanceNumber(num) \
            is address.FeatureInstanceNumber(num)
        assert address.FeatureInstanceGroup(num) \
            is address.FeatureInstanceGroup(num)
        assert address.FeatureInstanceType(num) \
            is address.FeatureInstanceType(num)
    assert address.FeatureInstanceBroadcast() \
        is address.FeatureInstanceBroadcast()
    assert address.InstanceBroadcast() is address.InstanceBroadcast()
    assert address.FeatureDevice() is address.FeatureDevice()
    assert address.Device() is address.Device()


def test_instance_abc() -> None:
    with pytest.raises(TypeError):
        address.Instance(0)
    with pytest.raises(TypeError):
        address._AddressedInstance(0)
    with pytest.raises(TypeError):
        address._UnaddressedInstance()


def test_address_match_args() -> None:
    match address.GearShort(12):
        case address.GearShort(a):
            assert a == 12
        case _:
            pytest.fail("GearShort did not match")

    match address.DeviceShort(23):
        case address.DeviceShort(a):
            assert a == 23
        case _:
            pytest.fail("DeviceShort did not match")

    match address.GearGroup(12):
        case address.GearGroup(a):
            assert a == 12
        case _:
            pytest.fail("GearGroup did not match")

    match address.DeviceGroup(23):
        case address.DeviceGroup(a):
            assert a == 23
        case _:
            pytest.fail("DeviceGroup did not match")


def test_instance_match_args() -> None:
    match address.ReservedInstance(0xf8):
        case address.ReservedInstance(a):
            assert a == 0xf8
        case _:
            pytest.fail("ReservedInstance did not match")

    match address.InstanceGroup(3):
        case address.InstanceGroup(a):
            assert a == 3
        case address.InstanceNumber(a):
            pytest.fail("InstanceNumber matched InstanceGroup")
        case _:
            pytest.fail("InstanceGroup did not match")


def test_event_source_roundtrip() -> None:
    seen_schemes: set[address.EventScheme] = set()
    for data in range(0x4000):
        orig_frame = frame.ForwardFrame(24, data << 10)
        source = address.EventSource.from_frame(orig_frame)
        if source:
            seen_schemes.add(source.scheme)
            new_frame = frame.ForwardFrame(24)
            source.add_to_frame(new_frame)
            assert new_frame[23:10] == orig_frame[23:10]
    assert len(seen_schemes) == 5


def test_event_source_equality() -> None:
    assert address.EventSourceInstanceGroup(
        address.InstanceGroup(0), address.InstanceType(5)) \
        == address.EventSourceInstanceGroup(
            address.InstanceGroup(0), address.InstanceType(5))
    assert address.EventSourceInstance(
        address.InstanceNumber(5), address.InstanceType(6)) \
        != address.EventSourceDeviceGroup(
            address.DeviceGroup(6), address.InstanceType(5))


def test_event_source_hashability() -> None:
    sources: set[address.EventSource] = set()
    for data in range(0x4000):
        source = address.EventSource.from_frame(
            frame.ForwardFrame(24, data << 10))
        if source:
            sources.add(source)

    assert len(sources) == (pow(2, 11) * 2) + (pow(2, 10) * 3)


def test_event_source_abc() -> None:
    with pytest.raises(TypeError):
        address.EventSource()  # type: ignore[abstract]


def test_event_source_match_args() -> None:
    match address.EventSourceInstance(
            address.InstanceNumber(1), address.InstanceType(2)):
        case address.EventSourceInstance(i_num, i_type):
            assert i_num == address.InstanceNumber(1)
            assert i_type == address.InstanceType(2)
        case _:
            pytest.fail("EventSourceInstance did not match")

    match address.EventSourceInstance(
            address.InstanceNumber(2), address.InstanceType(3)):
        case address.EventSourceInstance(
                address.InstanceNumber(a), address.InstanceType(b)):
            assert a == 2
            assert b == 3
        case _:
            pytest.fail("EventSourceInstance did not match [int extract]")

    match address.EventSourceDevice(
            address.DeviceShort(1), address.InstanceType(2)):
        case address.EventSourceDevice(ds, i_type):
            assert ds == address.DeviceShort(1)
            assert i_type == address.InstanceType(2)
        case _:
            pytest.fail("EventSourceDevice did not match")

    match address.EventSourceDeviceInstance(
            address.DeviceShort(1), address.InstanceNumber(2)):
        case address.EventSourceDeviceInstance(ds, i_num):
            assert ds == address.DeviceShort(1)
            assert i_num == address.InstanceNumber(2)
        case _:
            pytest.fail("EventSourceDeviceInstance did not match")

    match address.EventSourceDeviceGroup(
            address.DeviceGroup(1), address.InstanceType(2)):
        case address.EventSourceDeviceGroup(dg, i_type):
            assert dg == address.DeviceGroup(1)
            assert i_type == address.InstanceType(2)
        case _:
            pytest.fail("EventSourceDeviceGroup did not match")

    match address.EventSourceInstanceGroup(
            address.InstanceGroup(1), address.InstanceType(2)):
        case address.EventSourceInstanceGroup(i_group, i_type):
            assert i_group == address.InstanceGroup(1)
            assert i_type == address.InstanceType(2)
        case _:
            pytest.fail("EventSourceInstanceGroup did not match")
