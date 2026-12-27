# Broflixx CloudStream JVM bridge

This is an optional, separate JSON-lines bridge. It does not contain the CloudStream Android app, does not copy CloudStream source, and does not bundle third-party provider extensions.

The bridge is deliberately empty unless an approved adapter is supplied through:

```bash
export BROFLIXX_CLOUDSTREAM_ADAPTER_CLASS=com.example.ApprovedAdapter
export BROFLIXX_CLOUDSTREAM_ADAPTER_APPROVED=1
```

The adapter must implement `ApprovedCloudStreamAdapter`, return only lawful/authorized sources, and be reviewed before use. The bridge filters source URLs to HTTP(S)/file schemes and rejects sources that are not marked authorized or that use unsupported source kinds.

Build:

```bash
gradle installDist
```

Configure Broflixx with a JSON command array:

```bash
export BROFLIXX_CLOUDSTREAM_BRIDGE='["cloudstream-bridge/build/install/broflixx-cloudstream-bridge/bin/broflixx-cloudstream-bridge"]'
broflixx providers enable cloudstream-jvm-bridge
broflixx providers test
```

The Python side uses a long-lived JVM process, newline-delimited JSON, timeouts, `shell=False`, and strict response validation. It is disabled by default.

## Licensing

The main CloudStream repository is GPL-3.0 and Android/JVM Multiplatform. This bridge does not include CloudStream code. If you build an adapter against CloudStream's library JAR, review and comply with the GPL-3.0 terms, preserve notices, and provide corresponding source as required when distributing the resulting work. Process separation is an engineering boundary, not legal advice.
