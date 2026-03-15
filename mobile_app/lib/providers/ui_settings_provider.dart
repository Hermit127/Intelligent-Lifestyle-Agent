import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// UI 设置 Provider（如卡片透明度）
class UiSettingsProvider extends ChangeNotifier {
  static const String _cardOpacityKey = 'ui_card_opacity';

  // 取值范围 [0.00, 0.90]
  double _cardOpacity = 0.62;

  double get cardOpacity => _cardOpacity;

  UiSettingsProvider() {
    _loadSettings();
  }

  Future<void> _loadSettings() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final value = prefs.getDouble(_cardOpacityKey);
      if (value != null) {
        _cardOpacity = value.clamp(0.00, 0.90);
        notifyListeners();
      }
    } catch (e) {
      debugPrint('加载 UI 设置失败: $e');
    }
  }

  Future<void> setCardOpacity(double value) async {
    final normalized = value.clamp(0.00, 0.90);
    if ((normalized - _cardOpacity).abs() < 0.001) return;

    _cardOpacity = normalized;
    notifyListeners();

    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setDouble(_cardOpacityKey, _cardOpacity);
    } catch (e) {
      debugPrint('保存 UI 设置失败: $e');
    }
  }
}
