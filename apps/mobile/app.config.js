// Build settings from environment variables: the profiles in eas.json, or .env.local on a laptop
// (Expo CLI reads it; it is git-ignored). With none set, the app uses app.json as it is: an
// ordinary build with no Research Lab and HTTPS only.
//   LUNGGUARD_API_URL  the API address; "lan" means this computer's Wi-Fi address on port 8000
//   LUNGGUARD_SANDBOX  "1" for a sandbox (demo) build: the Research Lab may open, the server
//                      address can be changed in the app, and plain HTTP to a laptop is allowed
const os = require('os');

function wifiAddress() {
  for (const addresses of Object.values(os.networkInterfaces())) {
    for (const a of addresses ?? []) {
      if (a.family === 'IPv4' && !a.internal && a.address.startsWith('192.168.')) return a.address;
    }
  }
  return '127.0.0.1';
}

module.exports = ({ config }) => {
  const sandbox = process.env.LUNGGUARD_SANDBOX === '1';
  const url = process.env.LUNGGUARD_API_URL;
  const apiBaseUrl =
    url === 'lan' ? `http://${wifiAddress()}:8000` : url || config.extra.apiBaseUrl;
  return {
    ...config,
    name: sandbox ? 'Pulmo Path Demo' : config.name,
    plugins: [
      ...config.plugins,
      ['expo-build-properties', { android: { usesCleartextTraffic: sandbox } }],
    ],
    extra: { ...config.extra, apiBaseUrl, sandbox },
  };
};
