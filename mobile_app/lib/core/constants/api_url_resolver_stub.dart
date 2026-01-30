/// Web 平台：无 dart:io，使用 env 或 localhost
String resolveBaseUrl(Map<String, String?> env) {
  final v = env['API_BASE_URL']?.trim();
  if (v != null && v.isNotEmpty) return v;
  return 'http://localhost:8000/api/v1';
}
