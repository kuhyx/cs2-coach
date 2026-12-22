/// The public browser version (kuhy.duckdns.org/apps/cs2-coach).
library;

/// True in the build with `--dart-define=SITE_APP=true`: no coach to reach,
/// everything is in the browser.
const siteApp = bool.fromEnvironment('SITE_APP');
