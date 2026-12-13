"""
Commands, responses and events from IEC 62386 part 303: "Input devices —
Occupancy sensor"
"""
from __future__ import annotations

from typing import NamedTuple, Literal, Optional

from dali import command, address
from dali.device import general

# "3" corresponds with "Part 303", as per Table 4 of IEC 62386 part 103
instance_type = address.InstanceType(3)


class OccupancyEventData(NamedTuple):
    """
    IEC 62386 part 303 defines several event encodings which may be sent in
    a single event notification - for example, both "Occupied", "Movement",
    and "Movement sensor" may be encoded in a single notification. Rather
    than having one Python class per possible combination, instead a named
    tuple is used to flag which properties are set for a certain
    notification.

    * movement: True for "Movement", otherwise False for "No Movement"
    * occupied: True for "Occupied", otherwise False for "Vacant"
    * repeat: True if this is a repeated event (interval set by report timer)
    * sensor_type: Either the literal strings "presence" or "movement"
    """

    movement: bool
    occupied: bool
    repeat: bool = False
    sensor_type: Literal["presence", "movement"] = "movement"

    def to_event_info(self) -> int:
        info = 0
        if self.movement:
            info = info | 0x1
        if self.occupied:
            info = info | 0x2
        if self.repeat:
            info = info | 0x4
        if self.sensor_type == "movement":
            info = info | 0x8
        return info

    @classmethod
    def from_event_info(cls, info: int) -> OccupancyEventData:
        return cls(movement=(info & 0x1 == 0x1),
                   occupied=(info & 0x2 == 0x2),
                   repeat=(info & 0x4 == 0x4),
                   sensor_type="movement"
                   if (info & 0x8 == 0x8)
                   else "presence")


class OccupancyEvent(general._Event):
    """
    Encodes and decodes messages defined in IEC 62386 part 303

    Occupancy Events contain several flags, which must be set during
    initialisation using the `OccupancyEventData` named tuple.
    """

    # "3" corresponds with "Part 303", as per Table 4 of IEC 62386 part 103
    instance_type = instance_type

    # Occupancy events contain some extra information, wrapped in a dataclass
    event_data: OccupancyEventData

    def __init__(self, source: address.EventSource, data: OccupancyEventData) -> None:
        self.event_data = data
        super().__init__(source, data.to_event_info())

    @classmethod
    def from_event_info(
            cls, source: address.EventSource, event_info: int
    ) -> Optional[OccupancyEvent]:
        if event_info & 0x3f0 != 0:
            return None
        return cls(source, OccupancyEventData.from_event_info(event_info))

    @property
    def movement(self) -> bool:
        return self.event_data.movement

    @property
    def occupied(self) -> bool:
        return self.event_data.occupied

    @property
    def repeat(self) -> bool:
        return self.event_data.repeat

    @property
    def sensor_type(self) -> Literal["presence", "movement"]:
        return self.event_data.sensor_type


###############################################################################
# Event Filters from Part 303 Table 3 start here
###############################################################################


class InstanceEventFilter(general.InstanceEventFilter):
    """
    Event Filters for an occupancy instance, as defined in Part 303 Table 3
    """

    occupied = 0b00000001
    vacant = 0b00000010
    repeat = 0b00000100
    movement = 0b00001000
    no_movement = 0b00010000


###############################################################################
# Commands from Part 303 Table 10 start here
###############################################################################


class _OccupancyCommand(general._StandardInstanceCommand):
    """
    An extension of the standard commands, addressed to an occupancy control
    device instance
    """
    pass


class CatchMovement(_OccupancyCommand):
    """
    Enabling the event filter for "movement" can result in bursts of
    transmissions that could flood the bus. To mitigate this, the Catch Movement
    command can be used - which tells the device to temporarily enable movement
    events for only the first detected movement - then the movement event is
    disabled again.

    If the movement event is already enabled then the Catch Movement command is
    ignored.

    The event filter is not modified by this command.
    """

    inputdev = True
    _opcode = 0x20


class SetHoldTimer(_OccupancyCommand):
    """
    The hold timer is only implemented for movement based sensors. The hold
    timer is used to determine if an area should still be considered "occupied"
    some time after movement was last detected, i.e. detection of movement will
    set the area as "occupied" and start the hold timer running; each subsequent
    detection of movement will restart the timer and the "occupied" state will
    remain; when the hold timer expires the area will be considered "vacant".

    Hold Timer increments in intervals of 10 seconds, i.e. the raw value needs
    to be multiplied by 10 seconds to get the actual value.
    """

    inputdev = True
    uses_dtr0 = True
    sendtwice = True
    _opcode = 0x21


class SetReportTimer(_OccupancyCommand):
    """
    The Report Timer (T_repeat) sets the interval between "repeat" messages.
    These are sent regardless of the state of the input has not changed.

    Report Timer increments in intervals of 1 second, i.e. the raw value is the
    actual value, in seconds.
    """

    inputdev = True
    uses_dtr0 = True
    sendtwice = True
    _opcode = 0x22


class SetDeadtimeTimer(_OccupancyCommand):
    """
    If the Deadtime Timer is set, the instance shall not send out an event until
    the Deadtime Timer has expired. The Deadtime Timer is restarted every time
    an event is sent.

    NOTE: The purpose of the Deadtime Timer is to increase the effective bus
    bandwidth availability. It is not intended to be used as a hold timer.

    Deadtime Timer increments in intervals of 50 ms, i.e. the raw value needs
    to be multiplied by 50 ms to get the actual value.
    """

    inputdev = True
    uses_dtr0 = True
    sendtwice = True
    _opcode = 0x23


class CancelHoldTimer(_OccupancyCommand):
    """
    If the hold timer is implemented and the timer is running, this command
    clears the timer and generates a "vacant" trigger.
    """

    inputdev = True
    _opcode = 0x24


class QueryDeadtimeTimer(_OccupancyCommand):
    """
    Gets the current value for Deadtime Timer

    See also: SetDeadtimeTimer

    Deadtime Timer increments in intervals of 50 ms, i.e. the raw value needs
    to be multiplied by 50 ms to get the actual value.
    """

    inputdev = True
    response = command.NumericResponse
    _opcode = 0x2C


class QueryHoldTimer(_OccupancyCommand):
    """
    Gets the current value for Hold Timer

    See also: SetHoldTimer

    Hold Timer increments in intervals of 10 seconds, i.e. the raw value needs
    to be multiplied by 10 seconds to get the actual value.
    """

    inputdev = True
    response = command.NumericResponse
    _opcode = 0x2D


class QueryReportTimer(_OccupancyCommand):
    """
    Gets the current value for Report Timer

    See also: SetReportTimer

    Report Timer increments in intervals of 1 second, i.e. the raw value is the
    actual value, in seconds.
    """

    inputdev = True
    response = command.NumericResponse
    _opcode = 0x2E


class QueryCatching(_OccupancyCommand):
    """
    Queries if "movement catching" is running

    See also: CatchMovement
    """

    inputdev = True
    response = command.YesNoResponse
    _opcode = 0x2F
