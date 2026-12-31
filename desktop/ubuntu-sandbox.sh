# Lets the sandbox around the Partner's programs work on Ubuntu 24.04 and later
# (ADR 0026). Ubuntu keeps ordinary programs from making a sandbox of their own;
# this makes an exception for bubblewrap and for the helper of sandbox-runtime.
# Run as the administrator. The same lines are in docs/guide/install-details.md.
set -e
cat > /etc/apparmor.d/mathfactory-sandbox <<'EOF'
abi <abi/4.0>,
profile mathfactory-bwrap /usr/bin/bwrap flags=(unconfined) { userns, }
profile mathfactory-seccomp /**/sandbox-runtime/vendor/seccomp/*/apply-seccomp flags=(unconfined) { userns, }
EOF
if [ -e /etc/apparmor.d/bwrap-userns-restrict ]; then
  mkdir -p /etc/apparmor.d/disable
  ln -sf /etc/apparmor.d/bwrap-userns-restrict /etc/apparmor.d/disable/
  apparmor_parser -R /etc/apparmor.d/bwrap-userns-restrict || true
fi
apparmor_parser -r /etc/apparmor.d/mathfactory-sandbox
