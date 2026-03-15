import 'dart:io' show Platform;

String _normalizeMobileLocalhost(String url) {
  if (!Platform.isAndroid) return url;
  try {
    final uri = Uri.parse(url);
    final host = uri.host.toLowerCase();
    if (host == '127.0.0.1' || host == 'localhost') {
      // Android 模拟器访问宿主机需使用 10.0.2.2
      return uri.replace(host: '10.0.2.2').toString();
    }
  } catch (_) {
    // 保持原值，避免因无效 URL 影响现有行为
  }
  return url;
}

/// 桌面/移动端：按平台选择 baseUrl
String resolveBaseUrl(Map<String, String?> env) {
  if (Platform.isWindows || Platform.isMacOS || Platform.isLinux) {
    // Windows/macOS/Linux 本机运行，默认 localhost（不继承 API_BASE_URL，因其多为 Android 的 10.0.2.2）
    final v = env['API_BASE_URL_WINDOWS']?.trim();
    if (v != null && v.isNotEmpty) return v;
    return 'http://127.0.0.1:8000/api/v1';
  }
  // Android / iOS
  if (Platform.isAndroid) {
    // 若配置了 Android 专用地址（如 adb reverse 场景的 127.0.0.1），优先使用。
    final androidUrl = env['API_BASE_URL_ANDROID']?.trim();
    if (androidUrl != null && androidUrl.isNotEmpty) return androidUrl;
  }
  final v = env['API_BASE_URL']?.trim();
  if (v != null && v.isNotEmpty) return _normalizeMobileLocalhost(v);
  return 'http://10.0.2.2:8000/api/v1';
}
