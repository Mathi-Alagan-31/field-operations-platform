// Secure token storage.
//
// WHY flutter_secure_storage and NOT SharedPreferences:
//   Tokens are bearer secrets — anyone holding them IS the user. SharedPreferences
//   stores plaintext in app-private (but trivially extractable on rooted devices)
//   storage. secure_storage uses the OS Keystore (Android) / Keychain (iOS), which
//   are hardware-backed and the correct place for credentials.
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

class TokenStore {
  static const _accessKey = 'access_token';
  static const _refreshKey = 'refresh_token';
  final _storage = const FlutterSecureStorage();

  Future<void> save({required String access, required String refresh}) async {
    await _storage.write(key: _accessKey, value: access);
    await _storage.write(key: _refreshKey, value: refresh);
  }

  Future<void> saveAccess(String access) =>
      _storage.write(key: _accessKey, value: access);

  Future<String?> get access => _storage.read(key: _accessKey);
  Future<String?> get refresh => _storage.read(key: _refreshKey);

  Future<void> clear() async {
    await _storage.delete(key: _accessKey);
    await _storage.delete(key: _refreshKey);
  }
}
