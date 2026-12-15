"""Tests for IEC 62386 part 306 general sensor support."""

from dali.address import DeviceShort, InstanceNumber, InstanceType, \
    EventSourceDevice
from dali.device import general, general_sensor
from dali.device.general_sensor import (
    instance_type,
    AlarmEventData,
    AlarmState,
    GeneralSensorAlarmEvent,
    GeneralSensorEvent,
    MeasurementVariable,
    QuantityName,
    UnitOfMeasurement,
)


def test_measurement_event_round_trip() -> None:
    """Test encoding and decoding a measurement event."""
    event = GeneralSensorEvent(
        EventSourceDevice(DeviceShort(3), instance_type), 0x155)

    assert event.measured_value == 0x155
    decoded = general._Event.from_frame(event.frame)
    assert isinstance(decoded, GeneralSensorEvent)
    assert decoded.measured_value == 0x155


def test_an_alarm_payload_is_not_a_measurement_event() -> None:
    """Test bits 9 and 8 clear decode as an alarm, not as a measurement."""
    decoded = general_sensor._GeneralSensorEvent.from_event_info(
        EventSourceDevice(DeviceShort(3), instance_type), 0x001)

    assert isinstance(decoded, GeneralSensorAlarmEvent)
    assert not isinstance(decoded, GeneralSensorEvent)


def test_the_reserved_encoding_is_refused() -> None:
    """Test Table 1's 0b01xxxxxxxx is not decoded as either kind.

    Returning None leaves 'from_frame' to decode the message as an
    UnknownEvent, so it still reaches the application as something that
    happened and was not understood.
    """
    assert general_sensor._GeneralSensorEvent.from_event_info(
        EventSourceDevice(DeviceShort(3), instance_type), 0x101) is None


def test_the_instance_type_is_decoded_by_the_dispatching_base() -> None:
    """Test the base, not either concrete class, owns the instance type."""
    assert general._Event._instance_types[instance_type] \
        is general_sensor._GeneralSensorEvent


# Part 306 Table 5 works through an example sequence of alarm events. These
# are the event information values it arrives at, for a device whose alarms
# 2 and 3 stay quiet throughout.
TABLE_5 = [
    (0b00000011, "alarm 0 activated", (0,), (0,)),
    (0b00001110, "alarm 0 deactivated, alarm 1 activated", (1,), (0, 1)),
    (0b00001000, "alarm 1 deactivated", (), (1,)),
    (0b00001100, "alarm 1 activated", (1,), (1,)),
]


def test_alarm_events_decode_as_the_standards_examples() -> None:
    """Test the worked examples from Part 306 Table 5."""
    for event_info, description, active, changed in TABLE_5:
        event = general_sensor._GeneralSensorEvent.from_event_info(
            EventSourceDevice(DeviceShort(3), instance_type), event_info)

        assert isinstance(event, GeneralSensorAlarmEvent), description
        assert event.active_alarms == active, description
        assert event.changed_alarms == changed, description


def test_alarm_events_round_trip() -> None:
    """Test an alarm event survives being encoded into a frame and decoded."""
    for event_info, description, active, changed in TABLE_5:
        data = AlarmEventData.from_event_info(event_info)
        event = GeneralSensorAlarmEvent(
            EventSourceDevice(DeviceShort(3), instance_type), data)

        assert event.event_data.to_event_info() == event_info, description
        decoded = general._Event.from_frame(event.frame)
        assert isinstance(decoded, GeneralSensorAlarmEvent), description
        assert decoded.event_data == data, description


def test_an_alarm_that_came_and_went_is_still_visible() -> None:
    """Test the state is a level and the change flag is an edge.

    The second row of Table 5 is the case worth having: alarm 0 is not
    activated by the time the message is sent, and only the change flag
    says it ever was.
    """
    event = general_sensor._GeneralSensorEvent.from_event_info(
        EventSourceDevice(DeviceShort(3), instance_type), 0b00001110)

    assert isinstance(event, GeneralSensorAlarmEvent)
    assert event.event_data.alarm0 == AlarmState(activated=False, changed=True)
    assert 0 not in event.active_alarms
    assert 0 in event.changed_alarms


def test_every_alarm_is_reported_whether_or_not_it_exists() -> None:
    """Test all four states are always present.

    A device with one alarm and a device with four send the same quiet
    bits, so these are never evidence that four alarms exist.
    """
    event = general_sensor._GeneralSensorEvent.from_event_info(
        EventSourceDevice(DeviceShort(3), instance_type), 0b00000011)

    assert isinstance(event, GeneralSensorAlarmEvent)
    assert len(event.event_data) == 4
    assert event.event_data.alarm2 == AlarmState(activated=False, changed=False)
    assert event.event_data.alarm3 == AlarmState(activated=False, changed=False)


def test_the_event_filter_covers_part_306_table_2() -> None:
    """Test every bit the standard defines is named.

    Only the measured value report is enabled by default; without the
    alarm bits there is no way to ask a device for an alarm event at all.
    """
    assert [flag.name for flag in general_sensor.InstanceEventFilter] == [
        "measured_value",
        "alarm0_activated", "alarm0_deactivated",
        "alarm1_activated", "alarm1_deactivated",
        "alarm2_activated", "alarm2_deactivated",
        "alarm3_activated", "alarm3_deactivated",
    ]
    # Part 306 reduces the event filter to two bytes
    assert general_sensor.InstanceEventFilter.dali_width() == 16


def test_measurement_variable_command() -> None:
    """Test the Part 306 measurement-variable query command."""
    command = general_sensor.QueryMeasurementVariable(DeviceShort(1), InstanceNumber(2))

    assert command._opcode == 0x5F
    assert command.uses_dtr0
    assert command.response is not None


def test_part_306_constants() -> None:
    """Test normative quantity and unit constants."""
    assert general_sensor.instance_type == InstanceType(6)
    assert MeasurementVariable.QUANTITY_NAME.value == 0x1E
    assert QuantityName.TEMPERATURE.value == 26
    assert QuantityName.RELATIVE_HUMIDITY.value == 29
    assert QuantityName.PRESSURE.value == 31
    assert QuantityName.CO2.value == 34
    assert QuantityName.VOC.value == 36
    assert QuantityName.AIR_QUALITY_INDEX.value == 46
    assert UnitOfMeasurement.CELSIUS.value == 9
    assert UnitOfMeasurement.PASCAL.value == 16
    assert UnitOfMeasurement.PERCENT.value == 50
    assert UnitOfMeasurement.PARTS_PER_MILLION.value == 53
