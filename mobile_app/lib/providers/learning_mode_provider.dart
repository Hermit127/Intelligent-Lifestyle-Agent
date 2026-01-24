import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// 学习模式状态管理
class LearningModeProvider extends ChangeNotifier {
  static const String _key = 'learning_mode_enabled';
  bool _isLearningMode = false;

  bool get isLearningMode => _isLearningMode;

  LearningModeProvider() {
    _loadMode();
  }

  Future<void> _loadMode() async {
    final prefs = await SharedPreferences.getInstance();
    _isLearningMode = prefs.getBool(_key) ?? false;
    notifyListeners();
  }

  Future<void> toggleMode() async {
    _isLearningMode = !_isLearningMode;
    final prefs = await SharedPreferences.getInstance();
    await prefs.setBool(_key, _isLearningMode);
    notifyListeners();
  }

  Future<void> setMode(bool enabled) async {
    if (_isLearningMode != enabled) {
      await toggleMode();
    }
  }
}
