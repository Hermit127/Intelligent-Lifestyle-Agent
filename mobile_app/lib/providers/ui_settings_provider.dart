import 'dart:io';

import 'package:flutter/foundation.dart';
import 'package:image_picker/image_picker.dart';
import 'package:path_provider/path_provider.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// UI 设置 Provider（卡片透明度 + 背景图片）
class UiSettingsProvider extends ChangeNotifier {
  static const String _cardOpacityKey = 'ui_card_opacity';
  static const String _bgTypeKey = 'ui_bg_type';
  static const String _bgValueKey = 'ui_bg_value';

  double _cardOpacity = 0.62;
  double get cardOpacity => _cardOpacity;

  /// "white" (default), "image" (local file), "network" (URL)
  String _bgType = 'white';
  String _bgValue = '';

  String get bgType => _bgType;
  String get bgValue => _bgValue;
  bool get hasCustomBackground => _bgType != 'white';

  UiSettingsProvider() {
    _loadSettings();
  }

  Future<void> _loadSettings() async {
    try {
      final prefs = await SharedPreferences.getInstance();

      final opacity = prefs.getDouble(_cardOpacityKey);
      if (opacity != null) _cardOpacity = opacity.clamp(0.00, 0.90);

      _bgType = prefs.getString(_bgTypeKey) ?? 'white';
      _bgValue = prefs.getString(_bgValueKey) ?? '';

      if (_bgType == 'image' && _bgValue.isNotEmpty) {
        if (!File(_bgValue).existsSync()) {
          _bgType = 'white';
          _bgValue = '';
        }
      }

      notifyListeners();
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

  Future<void> _deleteFileIfExists(String path) async {
    if (path.isEmpty) return;
    try {
      final file = File(path);
      if (await file.exists()) {
        await file.delete();
      }
    } catch (_) {
      // 删除旧背景文件失败时忽略，不影响主流程
    }
  }

  /// Set background from picked image bytes and persist to app directory.
  Future<void> setBackgroundImage(XFile sourceFile) async {
    try {
      final dir = await getApplicationDocumentsDirectory();
      final previousPath = _bgType == 'image' ? _bgValue : '';
      final fileName = 'bg_custom_${DateTime.now().millisecondsSinceEpoch}.jpg';
      final dest = File('${dir.path}/$fileName');
      final bytes = await sourceFile.readAsBytes();
      await dest.writeAsBytes(bytes, flush: true);

      _bgType = 'image';
      _bgValue = dest.path;
      notifyListeners();

      await _deleteFileIfExists(previousPath);

      final prefs = await SharedPreferences.getInstance();
      await prefs.setString(_bgTypeKey, _bgType);
      await prefs.setString(_bgValueKey, _bgValue);
    } catch (e) {
      debugPrint('保存背景图片失败: $e');
    }
  }

  /// Reset to default white background.
  Future<void> resetBackground() async {
    final previousPath = _bgType == 'image' ? _bgValue : '';
    _bgType = 'white';
    _bgValue = '';
    notifyListeners();

    await _deleteFileIfExists(previousPath);

    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setString(_bgTypeKey, 'white');
      await prefs.setString(_bgValueKey, '');
    } catch (e) {
      debugPrint('重置背景失败: $e');
    }
  }
}
