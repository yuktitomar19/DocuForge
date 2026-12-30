import 'package:web/web.dart' as web;

/// Central API configuration for DocuForge.
///
/// Resolution order:
/// 1. Explicit `--dart-define=API_BASE_URL=...` if provided at build/run time.
/// 2. Same origin when served through DocuForge's Docker Nginx proxy (port 8080 or non-localhost hosts).
/// 3. Direct backend `http://localhost:8003` when running via `flutter run -d chrome`.
class ApiConfig {
  static const String _envBaseUrl = String.fromEnvironment('API_BASE_URL');
  static const String _defaultLocalBackend = 'http://localhost:8003';

  static String get baseUrl {
    if (_envBaseUrl.isNotEmpty) {
      return _envBaseUrl;
    }

    final currentOrigin = web.window.location.origin;

    // When served from Docker Nginx on port 8080, proxy handles API paths on same origin.
    if (currentOrigin.endsWith(':8080')) {
      return currentOrigin;
    }

    // For local Flutter dev server (random port on localhost / 127.0.0.1).
    if (currentOrigin.contains('localhost') ||
        currentOrigin.contains('127.0.0.1')) {
      return _defaultLocalBackend;
    }

    // Deployed behind a reverse proxy on the same origin.
    return currentOrigin;
  }

  static bool get isDevelopment {
    final origin = web.window.location.origin;
    return origin.contains('localhost') || origin.contains('127.0.0.1');
  }
}
