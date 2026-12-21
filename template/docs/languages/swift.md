# Swift

- Boot one simulator yourself and test against its id (`-destination id=<UDID>`), so the build does not boot more devices.
- Limit each simulator you boot to one hour: `nohup sh -c 'sleep 3600; xcrun simctl shutdown <UDID>' >/dev/null 2>&1 &`. Shut it down when the task ends, and never run `shutdown all`, which stops other sessions' simulators.
