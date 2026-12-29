# Optional CereProc license delivery

Some devices report successful speech recognition yet lack a functioning
CereProc voice license (issue #64). OpenMoxie does not create, supply,
acquire, validate, or bypass the license. Only an operator who already has
authorization and a valid license for the target device should use this option.

By default the option is disabled. An operator may configure these environment
variables **on the OpenMoxie server process**, not the MQTT broker:

- `OPENMOXIE_CEREPROC_LICENSE_FILE`: absolute path to an operator-controlled,
  read-only mounted UTF-8 license file. The file is limited to 64 KiB.
- `OPENMOXIE_CEREPROC_DEVICE_IDS`: comma-separated exact device IDs authorized
  to receive that license. Wildcards are not supported. Both variables are
  required.

Keep license files out of the source tree, version control, logs and support
tickets. Only use this feature on a private MQTT broker with properly
authenticated devices and topic-level access controls. The allowlist cannot
prevent identity spoofing on an insecure broker. The existing Google Speech
license is not replaced. An invalid or missing file does not prevent the
server from replying to the license query.

This only implements the server-side query response with the maintainer's
documented protocol identifier, `cereproc`. It does not establish whether
particular firmware accepts, caches or works with a valid licensed file;
that requires a device owner with the appropriate license to test.
