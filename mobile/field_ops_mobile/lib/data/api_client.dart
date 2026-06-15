// Dio HTTP client + auth interceptor.
//
// The interceptor does two jobs so the rest of the app never thinks about tokens:
//   1. Attach the access token to every request.
//   2. On a 401 (access token expired), transparently use the refresh token to get
//      a new access token, then RETRY the original request once. If refresh also
//      fails, surface the 401 so the app can log the user out.
//
// This is exactly why we split access/refresh tokens on the backend: short access
// token = small blast radius if leaked; refresh keeps the user logged in for days.
import 'package:dio/dio.dart';

import '../config.dart';
import 'token_store.dart';

class ApiClient {
  ApiClient(this._tokens) {
    dio = Dio(BaseOptions(
      baseUrl: AppConfig.baseUrl,
      connectTimeout: const Duration(seconds: 10),
      receiveTimeout: const Duration(seconds: 10),
    ));
    dio.interceptors.add(_authInterceptor());
  }

  final TokenStore _tokens;
  late final Dio dio;

  InterceptorsWrapper _authInterceptor() {
    return InterceptorsWrapper(
      onRequest: (options, handler) async {
        // Don't attach a token to the auth endpoints themselves.
        if (!options.path.startsWith('/auth/')) {
          final token = await _tokens.access;
          if (token != null) {
            options.headers['Authorization'] = 'Bearer $token';
          }
        }
        handler.next(options);
      },
      onError: (e, handler) async {
        final isAuthCall = e.requestOptions.path.startsWith('/auth/');
        if (e.response?.statusCode == 401 && !isAuthCall) {
          final refreshed = await _tryRefresh();
          if (refreshed) {
            // Retry the original request with the new token.
            final clone = await _retry(e.requestOptions);
            return handler.resolve(clone);
          }
        }
        handler.next(e); // give up — caller handles (e.g. AuthBloc -> logout)
      },
    );
  }

  Future<bool> _tryRefresh() async {
    final refresh = await _tokens.refresh;
    if (refresh == null) return false;
    try {
      // Use a BARE Dio (no interceptor) to avoid an infinite 401->refresh loop.
      final bare = Dio(BaseOptions(baseUrl: AppConfig.baseUrl));
      final res = await bare.post('/auth/refresh', data: {'refresh_token': refresh});
      await _tokens.saveAccess(res.data['access_token'] as String);
      return true;
    } catch (_) {
      await _tokens.clear();
      return false;
    }
  }

  Future<Response<dynamic>> _retry(RequestOptions req) async {
    final token = await _tokens.access;
    final opts = Options(method: req.method, headers: {
      ...req.headers,
      'Authorization': 'Bearer $token',
    });
    return dio.request(
      req.path,
      data: req.data,
      queryParameters: req.queryParameters,
      options: opts,
    );
  }
}
