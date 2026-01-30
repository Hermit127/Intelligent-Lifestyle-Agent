import 'dart:io' show Platform;

/// 桌面/移动端：按平台选择 baseUrl
String resolveBaseUrl(Map<String, String?> env) {
  if (Platform.isWindows || Platform.isMacOS || Platform.isLinux) {
    // Windows/macOS/Linux 本机运行，默认 localhost（不继承 API_BASE_URL，因其多为 Android 的 10.0.2.2）
    final v = env['API_BASE_URL_WINDOWS']?.trim();
    if (v != null && v.isNotEmpty) return v;
    return 'http://127.0.0.1:8000/api/v1';
  }
  // Android / iOS
  final v = env['API_BASE_URL']?.trim();
  if (v != null && v.isNotEmpty) return v;
  return 'http://10.0.2.2:8000/api/v1';
}
