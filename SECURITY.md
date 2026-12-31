# Security

Math Factory runs on one person's computer and serves its pages there only. What is trusted, what a foreign project can do, and which risks are accepted is written down in [what is trusted, and what is not](docs/dev/security.md). For users, the short version is [Privacy and safety](docs/guide/privacy.md).

## Reporting a problem

Please report a security problem privately: on the repository's page, "Security" → "Report a vulnerability". If that is not available, open an issue that says only that you have something to report, without details, and you will be contacted.

Say which version you use (**Help → About**), what you did, and what somebody could gain. Leave out unpublished mathematics, and never send the private link.

Problems in the latest release are fixed. Older versions are not.

## Especially interesting

- A project folder that runs a program when it is only opened or looked at.
- A web page that reads a project or presses a button in Math Factory.
- A shared record that counts without its author's signature.
- Anything that leaves the computer without **Send** or **Run**.

Not a weakness: a machine check or an agent's review runs a project's own code. That is what they are for, and the page says so before.
