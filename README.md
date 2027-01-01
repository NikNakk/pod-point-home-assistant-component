# Pod Point Home Assistant Component

[![GitHub Release][releases-shield]][releases]
[![GitHub Activity][commits-shield]][commits]
[![License][license-shield]](LICENSE)

[![hacs][hacsbadge]][hacs]
![Project Maintenance][maintenance-shield]
[![Community Forum][forum-shield]][forum]

_Unofficial Home Assistant integration for [Pod Point][pod_point_web] Solo, Solo 3,
and Solo 3S home chargers._

This fork of [mattrayner's Pod Point integration][pod_point] uses the charger-centric
**Pod Home API as its primary interface**. It follows the current Pod Home app for
live charger state, boosts, tariffs, charging modes, delegated smart charging,
remote off-mode, and rewards. The older Pod Point API is retained only as a
limited compatibility fallback for accounts or chargers that are not yet
available through the Home API.

> **Fork status:** This repository is not included in the default HACS catalog;
> install it by adding `https://github.com/NikNakk/pod-point-home-assistant-component`
> as a custom Integration repository. If these changes are merged into the
> [upstream integration][pod_point], this fork will be deprecated in favour of
> upstream and users should migrate back to it.

> **NOTE:** PodPoint have made changes to their authentication system in June 2023 which may result in existing connections reporting Invalid Credentials, and users being unable to log in again with their existing password. 
> This can be fixed by going to https://charge.pod-point.com/login and reseting your password, and then re-authenticate with the integration.

## Features

The integration creates the following core entities:

Platform | Entities
--- | ---
`binary_sensor` | Cable status and cloud connection
`sensor` | Charger status, charge mode, boost end time, signal strength, last message, current and total energy, completed charge time, charge costs, and account balance
`number` | Persistent duration used by the Charge now switch
`switch` | Start or stop a timed Charge now boost
`update` | Installed firmware and update availability

The Home API also provides these entities when the corresponding feature and data
are available on the account:

Platform | Entities
--- | ---
`binary_sensor` | Pod Home smart charging and remote off-mode status
`sensor` | Connection quality, cheapest tariff, smart-charging maximum price, delegated vehicle battery, and reward wallet balances and points
`number` | Editable smart-charging maximum price
`select` | Smart charging priority and basic charging mode (Scheduled or Always on)
`switch` | Smart Charge Mode, backed by Pod Home delegated smart charging

Account balance and reward-wallet entities are grouped on a virtual **Pod Point
Account** device. Reward entities are created only when the Home API returns a
wallet for the account.

> Charge cost entities use the energy price configured in Pod Point. Pod Point
> considers a charge complete when the vehicle is disconnected, not when power
> delivery stops.

### Services

Service | Description | Parameters
--- | --- | ---
`pod_point.charge_now` | Start a timed charger boost | `device_id` or `config_entry_id`, plus at least one of `hours` (0–24), `minutes` (0–59), or `seconds` (0–59)
`pod_point.stop_charge_now` | Stop the active charger boost | `device_id` or `config_entry_id`
`pod_point.set_schedule` | Replace the complete seven-day basic-mode schedule | `device_id` or `config_entry_id`, plus seven entries in `schedules`; smart charging must be inactive

These services create and remove Pod Home charger boosts. They use the legacy
charge-override endpoint only for a charger that is unavailable through the Home
API. Accounts with more than one charger are not currently supported by these
services unless `device_id` is supplied. For backwards compatibility,
`config_entry_id` without a device continues to select the charger when the
account contains exactly one Pod.

The Charge now switch uses the value of the device's Charge now duration number.
That value is a persistent preset: changing it during an active boost affects the
next boost and does not alter the current boost.

![example][exampleimg]
![example][chargetimeimg]

## Installation

> **NOTE:** Due to a breaking change in version 1.0.0, upgrading from previous versions (<= 0.4.4) will cause devices to be duplicated. This can be fixed by removing the configuration and then re-adding.

### HACS (recommended)

This fork is not a default HACS repository. Add it as a custom repository first:

1. Open HACS and select **Integrations**.
2. Open the three-dot menu and select **Custom repositories**.
3. Enter `https://github.com/NikNakk/pod-point-home-assistant-component`,
   select **Integration** as the category, and choose **Add**.
4. Find **Pod Point** in HACS and install it.

Restart Home Assistant after installation. Then go to **Settings** → **Devices &
services**, select **Add integration**, and search for **Pod Point**.


### Manually

1. Using the tool of choice open the directory (folder) for your HA configuration (where you find `configuration.yaml`).
2. If you do not have a `custom_components` directory (folder) there, you need to create it.
3. In the `custom_components` directory (folder) create a new folder called `pod_point`.
4. Download _all_ the files from the `custom_components/pod_point/` directory (folder) in this repository.
5. Place the files you downloaded in the new directory (folder) you created.
6. Restart Home Assistant
7. In the HA UI go to "Configuration" -> "Integrations" click "+" and search for "Pod Point"

Using your HA configuration directory (folder) as a starting point you should now also have this:

```text
custom_compoenets/pod_point/static/...
custom_components/pod_point/translations/en.json
custom_components/pod_point/translations/sensor.en.json
custom_components/pod_point/__init__.py
custom_components/pod_point/api.py
custom_components/pod_point/binary_sensor.py
custom_components/pod_point/config_flow.py
custom_components/pod_point/const.py
custom_components/pod_point/entity.py
custom_components/pod_point/errors.py
custom_components/pod_point/manifest.json
custom_components/pod_point/sensor.py
custom_components/pod_point/switch.py
```

## Configuration is done in the UI

> **NOTE:** Due to a breaking change in version 1.0.0, upgrading from previous versions (<= 0.4.4) will cause devices to be duplicated. This can be fixed by removing the configuration and then re-adding.

Once you have installed either manually or via HACS, restart your home assistant instance and then setup the component by either choosing 'Add integration' and search for 'Pod Point', or through using an auto-discovered Pod on the integrations screen.

### Auto-discovered Pods

Pods are auto-discovered based on their DHCP host and client MAC address. Any device who's host starts with 'podpoint-*' whilst having a MAC address assigned to Espressif will trigger the auto-discovery feature.

## Statuses

Multiple statuses are reported by the main pod sensor. The statuses and their meaning are shown below:

status | display value | description
---|---|---
available | Available | Pod is available to charge, may now be replace with "idle"
unavailable | Unavailable | Pod is unavailable
charging | Charging | Pod is charging an EV
suspended-ev | Charged | Connected EV has suspended charging. Can mean 'Charged', or 'EV has a schedule set'. Will show as 'Charged' to align with the Pod Point app.
suspended-evse | Charging Paused | Charging has been paused by the Pod, could be a schedule, or the key at the bottom has been turned off, or the charger is balanging house power
idle | Ready | Pod is ready to charge when an EV is connected
pending | Pending | An action has been requested (disable charging, charge now, delete charge now, enable charging) but the Pod has not yet acknowledged it. Can take 10 minutes to update.
out-of-service | Out of service | This pod is not in service. Reach out to Pod Point for more information.
waiting-for-schedule | Waiting for schedule | Pod charging is currently blocked by schedule. Connecting your vehicle will *not* begin charging.
connected-waiting-for-schedule | Connected but waiting for schedule | Pod is connected to an EV but schedule is preventing charging
charge-override | Charging now (schedule override) | 'Charge now' has been used to override your pods schedule and start a charging session now.

## Charge Modes

Charge modes can be one of the following values, their meanings can be found below:

mode | description
---|---
smart | This is your pods 'default' option, charging will follow your schedule, along with other smart functionality including randomly offsetting start and end times to help prevent grid shock.
override | Your pod is in 'smart' mode, but you have set an override (a time period where your pod will ignore the schedule and charge). This is designed to be used when you need to charge ourside your normal schedule, and dont want to modify the underlying schedule.
manual | This mode means your pod is not set to a schedule, and does not follow the offsets for start and end times, when you plug it in, it will charge.

## Energy sensors

We populate two energy sensors for each pod connected to your account. These are for the *total* energy you have charged on a given pod and the *current* energy if you are connected and have a charge session ongoing.

If you want to add Pod Point stats to the built in energy dashboard, you should add the `Current Charge Energy` sensor as a device. This sensor reports when the value is reset and should allow you to track the energy usage of your pod.

> *Note:* The Pod Point APIs perform some rounding on the kWh values returned meaning they may be sightly lower than the true energy consumed. We are unable to address this within the component.

## Pod Home API behavior

Charger entities have the same unique IDs as in the upstream integration, whichever
API is used. This avoids creating duplicate entities when moving between the two.
Earlier betas of this fork used different IDs, which are migrated in place at startup.

If one Home API request fails, the last values are kept and everything else carries
on. Live charger state is kept for at most 15 minutes, as are all values while Pod
Point temporarily refuse requests from an account which has sent too many.

The Smart charging priority selector mirrors the app. “Prioritise a complete
charge” sets the preference to the highest configured tariff-period price, while
“Prioritise lowest cost” sets it to the lowest price. The priority selector and
maximum-price entities are unavailable while the charger is in basic mode.

The Basic charging mode selector is available only while delegated smart charging
is inactive. An open-ended charger override is shown as Always on, no active
override is Scheduled, and a timed boost leaves the selector unavailable rather
than misrepresenting the current mode.

Schedules are fetched into coordinator data using the library's canonical model;
they are not exposed as dozens of per-day entities. Use the
`pod_point.set_schedule` action to replace the complete week atomically. Its
`schedules` field must contain exactly one entry for every ISO weekday (Monday is
1 and Sunday is 7), with `start_time`, `end_day`, `end_time`, and `is_active` for
each entry. Set `end_day` to the following weekday for an overnight interval.

The integration fetches the existing week first and preserves Pod Point's
server-generated schedule IDs. It then builds canonical `ChargerSchedule`
objects and leaves collection-level validation—including overnight overlap and
24-hour limits—to `podpointclient`. Smart charging must be inactive. The action
checks the cached mode for an immediate error, and the library checks the live
mode again immediately before replacing the schedule.

### Moving to the upstream integration

Upstream supports Pod Home chargers from version 4.0.0. To move without duplicating
your entities:

1. Take a backup.
2. Update this fork to a version which includes the unique ID migration, and restart
   Home Assistant **before** installing upstream.
3. Check that the migration has worked: the log must not contain "Unable to migrate",
   and no entity should be missing. The pod ID comes from the legacy API, so if that
   was unavailable, restart again later. With debug logging on, this is logged as
   "Unable to look up pod IDs".
4. Replace this fork with upstream in HACS, and restart. Do not delete the Pod Point
   entry from **Devices & services**.

Entities which both have keep their entity IDs, settings and history. Upstream has no
equivalent of these, so they become unavailable or are removed:

- the Charge now switch and its duration (use the `pod_point.charge_now` action)
- smart charging priority and maximum price, and the cheapest tariff
- reward wallet, remote off-mode, connection quality and Pod Home smart charging status
- the `pod_point.set_schedule` action

Automations which set or check the Basic charging mode need changing, as its options
are `scheduled` and `always_on` upstream rather than `Scheduled` and `Always on`. The
charge mode sensor also shows `Scheduled` there when smart charging is off, where this
fork shows `Smart`.

To return to this fork, use 3.0.0-beta.9 or later. Earlier versions fail to load after
upstream has been installed, with "Invalid handler specified", because the two client
libraries overwrite each other.

### Legacy API compatibility

The legacy Pod Point API is no longer the integration's main interface. It is used
on a best-effort basis when a charger is not returned by the Home API, or when
**Use legacy API** is selected during setup or from the integration's reconfigure
flow. Legacy chargers receive the older **Charging Allowed** schedule switch
instead of the Pod Home smart-charging controls, and do not receive Home-only
tariff, reward, delegated-vehicle, remote off-mode, or smart-charging preference
entities.

Legacy compatibility is maintained to avoid abruptly dropping older chargers,
but new features are developed against the Home API and equivalent behavior is
not guaranteed for the fallback path.

## Cost sensors

In order to provide the `Total Cost` and `Last Completed Charge Cost` sensors, we are using `energy_cost` values provided from Pod Point per ***completed* charge. There are some caveats to bare in mind here:

* Energy use for each charge is rounded by Pod Point (see [Energy sensors](#energy-sensors) above) and energy costs are calculated on this rounded value.
* You must set an accurate kWh cost within the Pod Point app (and keep this up to date if your provider/cost per kWh changes

> Given the above rounding, in my opinion the cost values should be used as a guide rather than taken as gospel

>**Charges are considered complete by Pod Point when you disconnect the vehicle, not when power delivery stops.

## Firmware update notifications

If an update is detected for your device, a new repair entry will be created within Home Assistant, prompting you to update using the mobile app. Unforrunately, at this time it is not possible to trigger the firmware update from outside of the Pod Point app but to restrictions with the Pod Point APIs.

## Lovelace examples

### Header images

In the example below, and for the sensors created by this integration, there are a number of pod 'images' that are included for use in the UI, each image and model is listed below.

For the sensor that comes installed we will add the image based on your pod model number.

Pod Model | Image Link
--- | ---
Solo Universal | /api/pod_point/static/uc.png
Solo Tethered | /api/pod_point/static/2c.png
Solo 3 Universal | /api/pod_point/static/uc-03.png
Solo 3 Tethered | /api/pod_point/static/2c-03.png
Solo 3S Universal | /api/pod_point/static/uc-05.png

#### Which pod do I have?

![which pod][whichpodimg]

### Entities YAML example:

```yaml
type: entities
entities:
  - entity: sensor.psl_xxxxxx_status
    name: Pod Status
  - entity: sensor.psl_xxxxxx_charge_mode
    name: Charge Mode
  - entity: sensor.psl_xxxxxx_charge_override_end_time
    name: Charge Override Time Ends
  - entity: binary_sensor.psl_xxxxxx_cable_status
    name: Cable Status
  - entity: switch.psl_xxxxxx_smart_charge_mode
    name: Smart Charge Mode
  - entity: select.psl_xxxxxx_basic_charging_mode
    name: Basic Charging Mode
  - entity: select.psl_xxxxxx_smart_charging_priority
    name: Smart Charging Priority
  - entity: sensor.psl_xxxxxx_current_energy
    name: Current Energy
  - entity: sensor.psl_xxxxxx_total_energy
    name: Total Energy
  - entity: sensor.psl_xxxxxx_last_completed_charge_cost
    name: Last Completed Charge Cost
  - entity: sensor.psl_xxxxxx_total_cost
    name: Total Cost (completed charges)
title: Pod Point
header:
  type: picture
  image: /api/pod_point/static/uc-03.png # See above for options per-model
  tap_action:
    action: none
  hold_action:
    action: none
state_color: true
```

### Entity YAML examples:

#### Long format charge time
```yaml
type: entity
entity: sensor.psl_xxxxxx_completed_charge_time
attribute: long
name: Completed Charge Time (long)
```

#### Standard format charge time
```yaml
type: entity
entity: sensor.psl_xxxxxx_completed_charge_time
name: Completed Charge Time
attribute: formatted
```

## Contributions are welcome!

If you want to contribute to this please read the [Contribution guidelines](CONTRIBUTING.md)

### Development setup

If you want to develop with this locally and test within the devcontainer, ensure you follow the below setups (within the devcontainer):

```bash
make setup-debian
make setup
```

Once you have setup the environment with all of the dependencies, try running the tests:

```bash
make test
```

### Releases

Release tags use Semantic Versioning with a leading `v`, for example `v3.0.0`,
`v3.0.0-beta.1`, or `v3.0.0-rc.1`. Before tagging, set the same version (without
the leading `v`) in both `custom_components/pod_point/manifest.json` and
`custom_components/pod_point/version.py`.

Pushing a matching tag runs the full CI suite and, if it passes, publishes a
GitHub release with generated release notes. Tags containing a prerelease suffix
are published as GitHub prereleases.

***

[pod_point_web]: https://pod-point.com
[pod_point]: https://github.com/mattrayner/pod-point-home-assistant-component
[chargetimeimg]: https://github.com/mattrayner/pod-point-home-assistant-component/raw/3c7ebf994caf8eb5814859edc724e418c3e5746a/charge_time.png
[commits-shield]: https://img.shields.io/github/commit-activity/y/NikNakk/pod-point-home-assistant-component.svg?style=for-the-badge
[commits]: https://github.com/NikNakk/pod-point-home-assistant-component/commits/master
[hacs]: https://github.com/custom-components/hacs
[hacsbadge]: https://img.shields.io/badge/HACS-Custom-orange.svg?style=for-the-badge
[exampleimg]: https://github.com/mattrayner/pod-point-home-assistant-component/raw/48fdfe237f68c22d4098e8904926f534fdd49819/example.png
[whichpodimg]: https://github.com/mattrayner/pod-point-home-assistant-component/raw/bdb27d901f2bee5a741abb712785521b96191395/which_pod.png
[forum-shield]: https://img.shields.io/badge/community-forum-brightgreen.svg?style=for-the-badge
[forum]: https://community.home-assistant.io/
[license-shield]: https://img.shields.io/github/license/NikNakk/pod-point-home-assistant-component.svg?style=for-the-badge
[maintenance-shield]: https://img.shields.io/badge/maintainer-Nick%20Kennedy-blue.svg?style=for-the-badge
[releases-shield]: https://img.shields.io/github/v/release/niknakk/pod-point-home-assistant-component?include_prereleases
[releases]: https://github.com/NikNakk/pod-point-home-assistant-component/releases
[hacs-add-repo]: https://hacs.xyz/docs/faq/custom_repositories
