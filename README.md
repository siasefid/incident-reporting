# Interactive Information Security Incident Reporting Guide

A local research prototype that guides employees through identifying and reporting suspected information security incidents. It gives incident-specific guidance and saves fictional reports on the user's computer. Destinations are simulated; reports are not sent to a real response team.

## Run 

You need Docker and a web browser. Use the image reference that have been provided. Python, Node.js, Git, and the source repository are not required.

Download the image:

```text
docker pull ghcr.io/siasefid/iits-incident-guide:v0.9.0
```

Start the app:

```text
docker run --name iits-incident-guide --detach --publish 127.0.0.1:8080:8080 --mount source=iits-incident-guide-reports,target=/data --read-only --tmpfs /tmp:rw,noexec,nosuid,size=16m,mode=1777 --cap-drop=ALL --security-opt=no-new-privileges:true --restart unless-stopped ghcr.io/siasefid/iits-incident-guide:v0.9.0
```

Open <http://localhost:8080>. Stop the app and keep its reports with `docker stop iits-incident-guide`; start it again with `docker start iits-incident-guide`. Reports remain in a named Docker volume.

## Run the development version

From the project directory, start the development frontend and backend:

```text
docker compose -f compose.dev.yaml up --build -d
```

Open <http://localhost:8080>. Stop the development services with `docker compose -f compose.dev.yaml down`; this preserves the development database.

## Project status

The  app is packaged as one container;  Local release images have been built for ARM64 and AMD64, with AMD64 tested under emulation.


