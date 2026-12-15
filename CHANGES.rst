Changes
=======

1.0 (in preparation)
--------------------

**This release is not guaranteed to be compatible with the 0.x series
of releases. Check these release notes carefully!**

Highlights
~~~~~~~~~~

- The library is now fully type-annotated.

- The way Response classes work has been made more consistent; see
  below.

- The way device Event classes work has been made more consistent with
  the rest of the library; see below.

- Documentation strings have been added to commands in
  ``dali.device.general``, and a number of response types have been
  fixed.

- Passing ``int`` as an address as a shorthand for
  ``address.GearShort`` or ``address.DeviceShort`` is now deprecated;
  it isn't included in the type annotations, and if you do it a
  DeprecationWarning will be issued.

- ``address.Address`` and ``address.Instance`` instances can now be
  used in sets, and as keys in dictionaries.

- Device drivers and their tests are no longer included; they have
  been moved to `dali-drivers`_.

Response class changes
~~~~~~~~~~~~~~~~~~~~~~

These changes are the most likely to cause problems with existing code
because their behaviour has had to be changed to enable sensible type
annotations:

- ``command.Response`` is now an abstract base class; it is no longer
  valid to use as a value for ``command.Command.response``

- ``command.Response`` is generically typed; subclasses declare the
  actual type of the ``command.Response.value`` property
  (eg. ``NumericResponse`` is declared as a ``Response[int]``)

- Accessing the ``value`` property will always yield a value of the
  declared type, or raise an exception. The property will no longer
  have string values like ``"(missing)"`` or ``"(error)"``.

- A new property ``valid`` has been added. If ``valid`` is True then
  accessing the ``value`` property is guaranteed to yield a valid
  value and not raise an exception.

- Two new properties ``missing`` and ``error`` have been added, to
  indicate whether an expected response was missing, or a response
  with a framing error was found where one was not expected.

- ``BitmapResponse`` now has a ``dict[str, bool]`` as its value
  (instead of the previous default ``Optional[BackwardFrame]``
  inherited from ``Response``), in addition to its existing ``status``
  property and per-bit attributes

- ``EnumResponse`` raises ``ValueError`` on access to its ``value``
  property if the value in the received frame does not exist in the
  enum; this hasn't changed. The ``valid`` property can now be used to
  check for this ahead of accessing ``value``. (Similarly for the new
  ``EnumResponseMask`` class.)

- Some new response classes have been added, with appropriate types:

  + ``OptionalNumericResponse``
  + ``OptionalNumericResponseMask``
  + ``EnumResponseMask``

The following commands have had their response types changed from
``Response``:

+-------------------------------------------------------+---------------------------------------------+
|                         Class                         |             New response class              |
+=======================================================+=============================================+
| ``dali.gear.converter.QueryDimmingCurve``             | ``QueryDimmingCurveResponse`` (new)         |
+-------------------------------------------------------+---------------------------------------------+
| ``dali.gear.emergency.QueryTestTiming``               | ``NumericResponse``                         |
+-------------------------------------------------------+---------------------------------------------+
| ``dali.gear.general.QueryExtendedFadeTime``           | ``QueryExtendedFadeTimeResponse`` (new)     |
+-------------------------------------------------------+---------------------------------------------+
| ``dali.gear.general.QueryGroupsZeroToSeven``          | ``QueryGroupsZeroToSevenResponse`` (new)    |
+-------------------------------------------------------+---------------------------------------------+
| ``dali.gear.general.QueryGroupsEightToFifteen``       | ``QueryGroupsEightToFifteenResponse`` (new) |
+-------------------------------------------------------+---------------------------------------------+
| ``dali.gear.general.QueryRandomAddressH``             | ``NumericResponse``                         |
+-------------------------------------------------------+---------------------------------------------+
| ``dali.gear.general.QueryRandomAddressM``             | ``NumericResponse``                         |
+-------------------------------------------------------+---------------------------------------------+
| ``dali.gear.general.QueryRandomAddressL``             | ``NumericResponse``                         |
+-------------------------------------------------------+---------------------------------------------+
| ``dali.gear.general.QueryExtendedVersionNumberMixin`` | ``NumericResponse``                         |
+-------------------------------------------------------+---------------------------------------------+
| ``dali.gear.general.ReadMemoryLocation``              | ``OptionalNumericResponse``                 |
+-------------------------------------------------------+---------------------------------------------+
| ``dali.gear.general.WriteMemoryLocation``             | ``OptionalNumericResponse``                 |
+-------------------------------------------------------+---------------------------------------------+
| ``dali.gear.incandescent.QueryDimmingCurve``          | ``QueryDimmingCurveResponse`` (new)         |
+-------------------------------------------------------+---------------------------------------------+
| ``dali.gear.incandescent.QueryDimmerTemperature``     | ``DimmerTemperatureResponse`` (new)         |
+-------------------------------------------------------+---------------------------------------------+
| ``dali.gear.incandescent.QuerySupplyFrequency``       | ``FrequencyResponse`` (new)                 |
+-------------------------------------------------------+---------------------------------------------+
| ``dali.gear.incandescent.QueryRMSLoadCurrent``        | ``LoadCurrentPctResponse`` (new)            |
+-------------------------------------------------------+---------------------------------------------+
| ``dali.gear.incandescent.QueryRealLoadPower``         | ``OptionalNumericResponse``                 |
+-------------------------------------------------------+---------------------------------------------+
| ``dali.gear.incandescent.QueryLoadRating``            | ``LoadCurrentRatingResponse`` (new)         |
+-------------------------------------------------------+---------------------------------------------+
| ``dali.gear.incandescent.QueryDimmingCurve``          | ``QueryDimmingCurveResponse`` (new)         |
+-------------------------------------------------------+---------------------------------------------+

The following response classes have been changed:

- ``dali.gear.general.QueryStatusResponse`` had an ``error`` property,
  but this clashed with the new ``response.error`` property. It has
  been renamed to ``ballast_error``.

- ``dali.gear.incandescent.VoltageResponse`` has been changed from
  being a ``Response`` subclass with no customisation (the class body
  was just ``pass``!) to a ``OptionalNumericResponseMask`` subclass
  that returns a voltage between 0 and 508, or "MASK".

- ``dali.gear.general.QueryDeviceTypeResponse`` is now a subclass of
  ``command.NumericResponse``. It retains its custom ``__str__()``
  behaviour.

- ``dali.gear.colour.QueryRBGWAFControlResponse.control_type`` now
  raises ``MissingResponse`` or ``ResponseError`` instead of returning
  ``"(error)"`` if the response frame is missing or bad. It now only
  returns ``"(error)"`` if bits 6 and 7 of the response are both set.

- ``dali.gear.colour.QueryAssignedColourResponse`` no longer returns
  ``"(error)"`` as its ``value`` property when an unknown response is
  received; instead it relies on the new default ``EnumResponse``
  behaviour and will raise a ``ValueError``.

- ``dali.device.general.QueryApplicationControllerError`` and
  ``dali.device.general.QueryInputDeviceError`` now have response
  class ``OptionalNumericResponseMask`` instead of
  ``NumericResponseMask``, since "NO" is a valid response from these
  commands.

- ``dali.device.general.QueryExtendedVersionNumber`` now has response
  class ``OptionalNumericResponse``, since "NO" is a valid response.

- ``dali.device.general.QueryInstanceError`` now has response class
  ``OptionalNumericResponseMask`` instead of ``NumericResponse``,
  since both NO and MASK are valid responses to this command.

- ``dali.device.general.QueryPrimaryInstanceGroup``,
  ``dali.device.general.QueryInstanceGroup1`` and
  ``dali.device.general.QueryInstanceGroup2`` now have response class
  ``NumericResponseMask`` instead of ``NumericResponse``, since a
  response of MASK indicates no group membership.

- ``dali.device.general.QueryInputValueLatch`` now has response class
  ``OptionalNumericResponse``, since a response of NO is valid.

- ``dali.device.general.QueryFeatureType`` now has response class
  ``NumericResponseMask`` since MASK is a valid response.

- ``dali.device.general.QueryNextFeatureType`` now has response class
  ``OptionalNumericResponse``, since a response of NO is valid.

- ``dali.device.general.WriteMemoryLocation`` and
  ``dali.device.general.DirectWriteMemory`` now have response class
  ``OptionalNumericResponse``, since they respond with NO when no
  value is written.

Event changes
~~~~~~~~~~~~~

Control devices can have a number of "instances" that correspond to
physical inputs or sensors connected to the device. A control device
with at least one instance is referred to as an "input device".

Event messages are transmitted by input devices to report that an
event has occurred (for example a button press) or a measurement has
changed. They carry source information according to one of five
schemes, described in IEC 62386 Part 103 Table 8. Each scheme provides
two separate items of information, chosen from: instance type,
instance number, device short address, device group, instance
group. The scheme to be used by an instance is configured using the
``dali.gear.general.SetEventScheme`` instance command.

Prior to this release, Event message instances had five attributes
corresponding to the five types of information listed in the previous
paragraph. Given an Event message instance, a program would have to
check multiple attributes to work out how to dispatch the event.

This release adds event source addressing to the ``dali.address``
module. ``dali.address.EventSource`` is the base class; there are five
subclasses ``EventSourceInstance``, ``EventSourceDevice``,
``EventSourceDeviceInstance``, ``EventSourceDeviceGroup`` and
``EventSourceInstanceGroup`` corresponding to the five event
schemes. Instances of these ``EventSource`` objects are hashable, so
they can be used as keys in dictionaries; programs receiving events
can just use a dictionary to dispatch the event to the appropriate receiver.

The ``dali.gear.general._Event`` base class for events now just has a
``source`` attribute indicating the source of the address. The ten
bits of "event info" from the event message are available as the
``event_info`` attribute, but clients should not need to access this
directly: the instance type-specific subclasses should interpret this
and present it in an instance type-specific way. (For example,
``dali.device.light.LightEvent`` has an ``illuminance`` attribute, and
``dali.device.occupancy.OccupancyEvent`` has ``movement``,
``occupied``, ``repeat`` and ``sensor_type`` attributes as before.)

The "device instance type mapper" used to look up the type of an
instance when the source uses the "device/instance" scheme (that
doesn't explicitly include the instance type) is now just a
dictionary. A compatible implementation remains in
``dali.device.helpers`` for now, but clients using this event scheme
are encouraged just to use a dict. A sequence to scan the bus for
instances and return a suitable dict has been added as
``dali.device.sequences.AutodiscoverDITM``.

Device power cycle events are now supported, through
``dali.gear.general.DevicePowerCycleEvent``. These have a completely
different format to other event messages, so this is not a subclass of
``_Event`` and does not have a ``source`` attribute. Instead it has
optional ``group`` and ``short_address`` attributes. Device power
cycle events are configured using the
``dali.gear.general.EnablePowerCycleNotification`` and
``dali.gear.general.DisablePowerCycleNotification`` device commands.

Part 306 alarm events are now decoded. Part 306 sends two kinds of event
message down one instance type, told apart by the top two bits of the
event information: bit 9 set is a measured value report, bits 9 and 8
both clear is an alarm, and bit 9 clear with bit 8 set is reserved.
``dali.device.general_sensor.GeneralSensorAlarmEvent`` carries the state
of all four alarms as an ``AlarmEventData`` named tuple of ``AlarmState``
pairs; each pair is a level (``activated``) and an edge (``changed``), so
an alarm that activated and cleared again between two transmissions is
still visible. The instance type is now decoded by a dispatching base
class, ``_GeneralSensorEvent``, rather than by the measurement event
class itself. ``general_sensor.InstanceEventFilter`` gains the eight
alarm enable bits from Part 306 Table 2; only the measured value report
is enabled by default, so without them there was no way to ask a device
for an alarm event at all.

Detailed changes
~~~~~~~~~~~~~~~~

- The use of metaclasses has been removed where possible, and replaced
  by ``__init_subclass__()``. This affects the ``Address``,
  ``Command`` and ``BitmapResponse`` classes. A metaclass is still
  used for ``MemoryValue`` to override ``__str__()`` on the class.

- The ``Command._register_subclass()`` method has been removed; if you
  were using it, extend ``__init_subclass__()`` instead.

- ``dali.gear.incandescent`` has several new response classes; see
  table above

- Gear-related sequences are moving from ``dali.sequences`` to
  ``dali.gear.sequences``. A DeprecationWarning will be raised if the
  old location is used. The new locations are available now for the
  following sequences:

  + ``dali.gear.sequences.QueryDeviceTypes``
  + ``dali.gear.sequences.QueryGroups``
  + ``dali.gear.sequences.SetGroups``
  + ``dali.gear.sequences.Commissioning``

- There is a new type alias for sequences,
  ``dali.sequences.DALISequence``. It's generic; you can customise it
  for the return type of your sequences, for example
  ``DALISequence[list[int]]`` declares that the sequence returns a
  list of int.

- Sequences are allowed to raise exceptions; sequence runners should
  catch the exception and pass it back to their caller after cleaning
  up.

- Sequences that yield ``sleep`` implicitly end their
  transaction. ``sleep`` now has a new attribute ``priority`` which,
  if set, indicates the priority to be used for the new transaction
  when the sequence continues. If unset, the priority used to start
  the sequence (provided by the caller to the sequence runner) is
  reused.

- There is a new sequence
  ``dali.gear.sequences.QueryIncandescentRealLoadPower`` that
  simplifies reading the real load power from incandescent control
  gear.

- ``dali.device.sequences.SetEventFilters`` and
  ``dali.device.sequences.QueryEventFilters`` raise
  ``MissingResponse`` or ``ResponseError`` instead of returning
  ``None`` if there was a problem reading the filters from the
  device.

- ``dali.device.sequences.QueryEventFilters`` should be passed an
  ``InstanceEventFilter`` class for ``filter_type``, rather than a
  module with an ``InstanceEventFilter`` attribute. A
  DeprecationWarning will be raised if you pass a module.

- ``dali.command.DITM`` is a type alias for the dictionary type that
  can be passed as the ``dev_inst_map`` argument to
  ``Command.from_frame()``.

- The legacy Device InstanceType Mapper implementation in
  ``dali.device.helpers.DeviceInstanceTypeMapper`` deprecates passing
  ints for ``short_address`` and ``instance_number``; pass
  ``dali.address.DeviceShort`` and ``dali.address.InstanceNumber``
  instead. It raises a DeprecationWarning if you pass ints to
  ``add_type()`` or ``get_type()``.

- ``dali.memory.location.MemoryValue`` implementation detail:
  ``MemoryValue.locations`` is defined to be either a single
  ``MemoryLocation`` or an iterable of ``MemoryLocation``. The
  metaclass used to rewrite ``MemoryValue.locations`` in place to
  always be an iterable, but this was very awkward for type checking:
  it retained its original type annotation. During class
  initialisation, ``MemoryLocation.locations`` is now left untouched,
  and a new attribute ``MemoryLocation._locations`` is created that is
  always an iterable.

- ``dali.memory.location.FixedScaleNumericValue`` now supports
  ``min_value``, ``max_value``, ``min_raw_value`` and
  ``max_raw_value`` attributes (the ``..._raw_value`` attributes
  operate on the underling raw int; the others operate on the scaled
  value)

- ``Command.devicetype`` now uses ``None`` rather than ``0`` to mean
  "no ``EnableDeviceType`` needed", which frees 0 to name the device
  type it is, fluorescent lamp control gear. The ``devicetype``
  parameter of ``Command.from_frame()`` follows suit, so a frame that
  was not preceded by ``EnableDeviceType`` no longer decodes as one
  that was preceded by ``EnableDeviceType(0)``. Code that passes
  ``devicetype=0`` to say "none" must pass ``None`` instead.

- New module ``dali.gear.fluorescent`` with the commands from IEC
  62386-201, fluorescent lamp control gear. Part 201 defines a single
  application extended command, ``QueryExtendedVersionNumber``.

- ``dali.device.general.Initialise`` has been given the same arguments
  as ``dali.gear.general.Initialise`` for consistency.

- ``dali.sequences.QueryDeviceTypes`` no longer rejects device type 0.
  It was comparing each answer against the previous one to check the
  required ascending order, but starting from 0 rather than from below
  the lowest valid device type, and never updating it.

- ``dali.sequences.QueryDeviceTypes`` now falls back to the method in
  Annex A.4 of IEC 62386-102 when control gear answers ``MASK`` without
  implementing ``QueryNextDeviceType``, as gear built to the 2009
  edition does. It enables each device type in turn and keeps those
  that answer ``QueryExtendedVersionNumber``, where it previously
  raised ``DALISequenceError``.

- ``dali.sequences.QueryDeviceTypes`` now probes by the same method
  when control gear answers 254 to ``QueryDeviceType``, instead of
  taking that as "no device type". 254 only carries that meaning from
  IEC 62386-102:2014 onwards; Annex B of the 2009 edition reserves
  128 to 254 for control devices, so gear built to that edition can
  answer 254 while implementing device types. Gear that really has
  none answers nothing to the probe and is still reported as having
  none.

- New package ``dali.firmware``, laid out like ``dali.gear`` and
  ``dali.device``. ``dali.firmware.general`` has the firmware transfer
  commands of IEC 62386-105, carried in 32-bit forward frames.
  Firmware transfer does not introduce a new address space:
  ``GearShort``, ``GearBroadcast``, ``GearBroadcastUnaddressed``,
  ``DeviceShort``, ``DeviceBroadcast`` and
  ``DeviceBroadcastUnaddressed`` list 32 in ``supported_frame_sizes``
  alongside their own size and encode into either, with bit 24 of the
  frame selecting the address space just as the frame size does in
  parts 102 and 103. There is no group addressing in part 105, so a
  group address is rejected as a destination, and an ``int`` is not
  accepted either because a short address on its own does not say
  which address space is meant.

- ``dali.firmware.sequences`` has sequences that transfer a firmware
  image to control gear or a control device, and that find the
  bus units supporting firmware transfer. These have not been run
  against hardware that accepts a firmware image; check them against
  the firmware update documentation for your product before use.

.. _dali-drivers: https://github.com/sde1000/dali-drivers

0.16 (2026-10-20)
-----------------

- Add a non-mutating connect(apply_settings=False) probe mode to
  serial device drivers [markus-becker-tridonic-com]

0.15 (2026-10-19)
-----------------

- Fix the licence expression in setup.cfg so it doesn't include
  unneeded quotes

- Fix a LUBA driver sync problem [markus-becker-tridonic-com]

0.14 (2026-10-19)
-----------------

- Unify ``send()`` and ``run_sequence()`` in some drivers; the
  ``send()`` method now accepts both sequences and individual
  commands, and includes an optional argument for priority
  [markus-becker-tridonic-com]

0.13 (2026-10-16)
-----------------

- Python 3.8 and Python 3.9 are no longer supported

- The Debian packaging script has been removed

- Add a sequence for commissioning control devices
  [markus-becker-tridonic-com]

- Update emergency lighting (DT1) to the 2022 version of the standard
  (the main addition being memory bank 208)
  [markus-becker-tridonic-com]

- Add Part 306 general sensor support [markus-becker-tridonic-com]

- LUBA Driver updates [markus-becker-tridonic-com]

0.12 (2026-10-16)
-----------------

Please note that this is the last release that will officially support
Python 3.8 and Python 3.9.

From release 1.0, drivers will be split out into a different package
and will no longer be present in python-dali. If you depend on the
drivers in python-dali, ensure your dependency is "<1.0" or similar.

Debian packaging scripts will be removed in release 0.13. Note that
there have never been official Debian packages released for
python-dali.

- Python 3.7 is no longer supported (it may work in practice but it is
  not included in testing)

- Driver updates [jktjkt, sikmir]

0.11 (2024-05-03)
-----------------

- Frame exception updates; See below. The ``new_exceptions`` parameter
  has been removed from the ``Frame()`` constructor and the
  ``Frame.pack_len()`` method.

- Method to control the power supply in the Lunatone DALI USB 30ma
  added to ``dali.driver.hid.tridonic`` [mbecker]

- Improved support for colour-control devices (device type 8) [jktjkt]

- Driver for Lunatine SCI RS232 [opieters]

- Driver for AL-DALI-HAT [rijimuge]

- Bug fixes to input device support [jktjkt]

Frame exception updates
-----------------------

The exceptions raised by ``dali.frame.Frame()`` and the
``Frame.pack_len()`` method are changing. In release versions <= 0.8,
if you pass an invalid sequence to initialise a ``Frame`` a
``TypeError`` will be raised. In release 0.9 this changed to
``ValueError``. If you pass an invalid length to ``pack_len()``,
currently a ``ValueError`` will be raised. In release 0.9 this changed
to ``OverflowError``.

To obtain the new behaviour when using release 0.8, pass
``new_exceptions=True`` to ``Frame()`` and ``pack_len()``. In release
0.9, you can to continue to obtain the old behaviour by passing
``new_exceptions=False``. In the release after that (provisionally
"0.10"), passing any value for ``new_exceptions`` will issue a warning
and in the release after *that*, the ``new_exceptions`` keyword
argument will be removed.

The new behaviour makes the library more consistent with the
exceptions raised by the native ``int.from_bytes()`` and
``int.to_bytes()`` methods.

0.10 (2022-10-24)
-----------------

- Python 3.6 is no longer supported.

- Frame exception updates; see above. The old behaviour is no longer
  available and passing ``new_exceptions`` when calling the
  ``Frame()`` constructor or the ``Frame.pack_len()`` method will
  issue a warning.

- The ``dali.address`` classes for gear and devices have been
  separated. ``dali.address.Short()`` has been split into
  ``dali.address.GearShort()`` and ``dali.address.DeviceShort()``;
  similar changes have been made to ``Group()``, ``Broadcast()`` and
  ``BroadcastUnaddressed()``. The old names are still present and
  usable for gear, and there is no plan to remove them. [sl-wallace]

- The 24-bit command support in ``dali.device.general`` has been
  improved: commands now have appropriate ``Response`` types. This
  code has now been tested against real hardware. [sl-wallace]

- The memory subsystem now supports access to the memory banks of
  24-bit control devices as well as 16-bit control gear. [sl-wallace]

- 24-bit event messages are supported. [sl-wallace]

- Support has been added for pushbutton devices (IEC 62386 part
  301). [sl-wallace]

- 24-bit frame support has been added to the async Tridonic
  driver. [sde1000]

- A driver has been added for Lunatone LUBA serial DALI
  interfaces. [sl-wallace]

- Support for colour devices (device type 8) has been added.
  [sl-wallace / Petr Ilgner]

- Support for occupancy sensors (IEC 62386 part 303). [sl-wallace]

- Support for light sensors (IEC 62386 part 304). [sl-wallace]

0.9 (2022-04-21)
----------------

- ``Command._devicetype``, ``Command.is_config`` and
  ``Command._response`` have been removed. (They were deprecated in
  release 0.7.)

- Frame exception updates; see above. The new behaviour is now the
  default, and the old behaviour can be accessed by passing
  ``new_exceptions=False`` when calling the ``Frame()`` constructor
  and the ``Frame.pack_len()`` method.

- Updated the Hasseb driver to use a more generally available HID
  library [dgomes]

0.8 (2021-12-02)
----------------

- Memory bank subsystem: command sequences to access and interpret the
  contents of memory banks [ferdinandkeil, sde1000]

- Frame exception updates; see above. The new behaviour can be
  accessed in this release by passing ``new_exceptions=True`` when
  calling the ``Frame()`` constructor and the ``Frame.pack_len()``
  method.

- Driver updates [jbaptperez, awahlig, rousveiga, rnixx]

0.7.1 (2020-09-02)
------------------

- Remove unused problematic imports from ``dali.driver.hasseb``
  [dgomes]

0.7 (2020-08-10)
----------------

- Frame improvements: add ``pack_len()`` method and simplify
  ``str(BackwardFrame())`` output

- Add ``Response.raw_value`` attribute to ``Response`` objects to give
  access to the underlying ``BackwardFrame`` of the response (or
  ``None`` if no response was received)

- Add ``NumericResponse`` and ``NumericResponseMask`` classes and make
  use of them where appropriate

- Rename some ``Command`` class attributes, removing the initial ``_``
  to indicate that they are public. The API now supports
  ``Command.response``, ``Command.devicetype``,
  ``Command.uses_dtr{0,1,2}``, ``Command.inputdev`` and
  ``Command.appctrl`` attributes.

- Add support for "sequences" of commands that implement higher-level
  operations. Initial sequences include commisioning of control gear
  (discovering bus units and assigning short addresses), reading the
  list of device types, querying and setting group membership.

- Remove the obsolete ``dali.bus`` module; all of the useful code from
  it is now implemented as sequences

- 4–5× performance improvement of the ``command.from_frame()``
  function

- Remove support for Python 2

- Some driver additions and changes [sde1000, hasseb, mhemeryck]


0.6 (2018-11-11)
----------------

- Python 3 fix in async Tridonic driver
  [jjonek]

- Updated Hasseb driver
  [dgomes]


0.5 (2017-05-15)
----------------

- Move tests to dedicated package.
  [rnix]

- Rename ``dali.device.Device._addressobj`` to
  ``dali.device.Device.address_obj`` since it is used as API in
  ``dali.command.Command``.
  [rnix]

- Move ``dali.device.Device`` class to ``dali.bus``, ``dali.device`` module
  has been removed which conflicted with ``dali.device`` package.
  [rnix]

- Add ``dali.exceptions`` module and move all DALI related exceptions to it.
  [rnix]

- Move ``dali.interfaces`` to ``dali.drivers.daliserver``.
  [rnix]

- Update Package structure documentation.
  [rnix]


0.4 (2017-03-19)
----------------

- PyPI support
  [dgomes]


0.3
---

- Python 3 support
  [sde1000]


0.2
---

- Introduce basic sync and async drivers.
  [rnix]

- Basic implementation of LUNATONE Dali USB driver.
  [rnix]


0.1
---

- Initial release.
  [sde1000]
