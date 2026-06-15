// Auth repository: wraps the /auth endpoints and token persistence.
import 'package:dio/dio.dart';

import '../config.dart';
import 'token_store.dart';

class AuthRepository {
  AuthRepository(this._tokens);
  final TokenStore _tokens;

  /// Login uses a BARE dio (no auth interceptor needed) and posts form-encoded
  /// data because the backend uses OAuth2PasswordRequestForm (username/password).
  Future<void> login(String email, String password) async {
    final bare = Dio(BaseOptions(baseUrl: AppConfig.baseUrl));
    final res = await bare.post(
      '/auth/login',
      data: {'username': email, 'password': password},
      options: Options(contentType: Headers.formUrlEncodedContentType),
    );
    await _tokens.save(
      access: res.data['access_token'] as String,
      refresh: res.data['refresh_token'] as String,
    );
  }

  Future<void> logout() => _tokens.clear();

  Future<bool> get isLoggedIn async => (await _tokens.access) != null;
}
