// App-wide configuration.
//
// baseUrl note for the interview/demo:
//   - Android emulator reaches the host machine at 10.0.2.2 (NOT localhost).
//   - iOS simulator can use localhost.
//   - On a real device / deployed: use your EC2 public URL.
class AppConfig {
  // Change to your EC2 URL for the deployed build, e.g. "http://13.234.x.x".
  static const String baseUrl = "http://10.0.2.2:8000";

  // WebSocket base (not used by the agent app, kept for parity/testing).
  static const String wsUrl = "ws://10.0.2.2:8000";

  // How often we capture + try to send a location fix.
  static const Duration pingInterval = Duration(seconds: 30);
}
