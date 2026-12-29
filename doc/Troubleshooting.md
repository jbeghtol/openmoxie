# Setup and connection troubleshooting

Start with the least disruptive checks. Record the OpenMoxie and device
software versions and the stage that fails. Keep the original installation
and database; do not delete data or reset a robot as a first diagnostic step.

## Docker reports "no configuration file provided" (#54)

Open a terminal in the directory containing the original
[docker-compose.yml](../docker-compose.yml). Check that the file was not
accidentally saved with an extra extension, and use the modern Compose command:

```sh
docker compose version
docker compose -f docker-compose.yml config --services
docker version
```

The second command validates the Compose configuration and prints service names
without rendering environment values. A missing file is a different failure
from an inaccessible Docker engine. If the server portion of `docker version`
errors, check whether Docker Desktop or the Docker Engine is running.

If the configuration is valid but pulling an image produces an HTTP 500 or
unexpected end of JSON, consult
[Docker Desktop troubleshooting](https://docs.docker.com/desktop/troubleshoot-and-support/troubleshoot/)
and [Docker Hub troubleshooting](https://docs.docker.com/docker-hub/troubleshoot/).
Check the Docker context, connectivity and registry status before retrying a
pull. Avoid broad `docker system prune -af`, volume deletion, factory reset or
reinstallation as initial steps: those can affect unrelated workloads and data.
If a restart is needed, schedule it and back up any existing OpenMoxie
`local/work` data securely before destructive maintenance. A backup can contain
private data and secrets; do not post it to GitHub.

## The server is wired, the robot is wireless (#41)

The server can connect over Ethernet while the robot uses Wi-Fi. They need
network reachability, not necessarily the same physical connection type. In
Setup, use the host address that is reachable from the robot's Wi-Fi network.
A guest SSID or VLAN may deliberately isolate clients from the wired LAN.
If using a hostname, confirm local DNS resolution; if not available, use an
appropriate stable private LAN address. Confirm the server and router
configuration before displaying a migration QR. Keep the service behind an
appropriate firewall; do not disable security or expose the broker publicly to
work around isolation.

## The QR face remains visible (#61)

If a compatible robot shows the OpenMoxie label and the intended local server
is running, confirm whether migration to that server has actually completed.
A Wi-Fi QR sets network access; the dashboard's migration QR identifies the
intended OpenMoxie endpoint. The reporter of #61 confirmed the migration QR
resolved their case. Use only the intended server's QR and do not migrate
unnecessarily if a device is already paired to the correct service.

## Startup animation, crossed ears, or no voice (#43, #62, #64)

First distinguish an offline device from an online device with failed speech.
A first startup can take several minutes. If a device stays stuck, record
whether the dashboard ever reports Online, whether the server succeeds at
speech recognition, and whether a simple authorized Puppet phrase plays. A
successful Puppet phrase bypasses speech recognition; a successful text
interaction alone does not prove the robot's microphone or voice engine works.

Do not assume all crossed-ear reports have the same cause. Note whether the
failure happens after sleep/wake, whether the robot heard speech but never
received a response, and whether it can speak at all. A legitimate CereProc
license may be needed by certain devices; no license or firmware file is
provided here. Do not copy license material from an unauthorized source.

If you open an issue, provide the versions, the specific stage, and a short
redacted error excerpt. Do not include API keys, licenses, device serial
numbers, private IPs, full conversation logs, or children's information.

## Firmware compatibility (#68)

This guide does not provide or reconstruct signed firmware. Use only
manufacturer-authorized firmware and recovery instructions for your exact
hardware and software version. Do not force-flash or erase partitions merely
because the dashboard or voice response fails.
