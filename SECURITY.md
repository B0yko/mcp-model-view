# Security

Use only the supplied synthetic tools, an empty client configuration and a dummy credential. Do not send live requests, user transcripts, environment dumps, tokens, or proprietary prompts in reports. The capture format intentionally excludes free text.

Only `run` launches a client. Use an isolated installation, not an executable from a
repository you are reviewing. Follow [the isolation instructions](docs/reproduce.md).
Keep captures outside the client installation. The same field checks apply before saving
and when replaying. Each JSON file must be at most 1 MiB. Validation checks consistency;
it cannot verify who recorded a capture. Do not publish a directory just because replay
succeeded: unrelated files are not part of the evidence check.

For a security concern contact the maintainer privately through [boiko.ai](https://boiko.ai). For a behavioral discrepancy, include the client version, probe mode and a redacted capture identifier.
