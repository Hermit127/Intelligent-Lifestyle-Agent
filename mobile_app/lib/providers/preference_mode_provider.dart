import 'package:flutter/material.dart';

import '../services/api_service.dart';

class PreferenceModeProvider extends ChangeNotifier {
  static const Map<String, Map<String, String>> modeLabels = {
    'conservative': {'zh': '保守模式', 'en': 'Conservative'},
    'standard': {'zh': '标准模式', 'en': 'Standard'},
    'exploratory': {'zh': '尝新模式', 'en': 'Exploratory'},
  };

  static const Map<String, Map<String, String>> modeDescriptions = {
    'conservative': {
      'zh': '优先推荐用户过往好评、低风险选项',
      'en': 'Prefer past favorites and low-risk options',
    },
    'standard': {
      'zh': '平衡新颖性与可靠性',
      'en': 'Balance novelty and reliability',
    },
    'exploratory': {
      'zh': '侧重推荐小众特色产品',
      'en': 'Focus on niche and unique finds',
    },
  };

  /// Maps legacy frontend mode names to unified backend names.
  static const Map<String, String> legacyToUnified = {
    'explorer': 'exploratory',
    'recommended': 'conservative',
    'balanced': 'standard',
    'normal': 'standard',
  };

  String _mode = 'standard';
  bool _loaded = false;

  String get mode => _mode;
  bool get loaded => _loaded;
  String getLabel([String lang = 'en']) =>
      modeLabels[_mode]?[lang] ?? modeLabels['standard']![lang]!;
  String getDescription([String lang = 'en']) =>
      modeDescriptions[_mode]?[lang] ?? '';

  /// The mode string to send as `recommendation_mode` / `attraction_mode`
  /// in API calls (backward-compatible with legacy frontend param names).
  String get apiModeParam => _mode;

  Future<void> load() async {
    if (_loaded) return;
    try {
      final data = await ApiService().getPreferredMode();
      _mode = data['mode'] ?? 'standard';
    } catch (_) {
      _mode = 'standard';
    }
    _loaded = true;
    notifyListeners();
  }

  Future<void> setMode(String newMode) async {
    final unified = legacyToUnified[newMode] ?? newMode;
    if (unified == _mode) return;
    try {
      await ApiService().updatePreferredMode(unified);
      _mode = unified;
      notifyListeners();
    } catch (e) {
      debugPrint('Failed to update mode: $e');
    }
  }
}
