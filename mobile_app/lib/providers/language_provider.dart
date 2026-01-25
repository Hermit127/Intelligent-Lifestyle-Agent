import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// 语言管理 Provider
class LanguageProvider extends ChangeNotifier {
  static const String _languageKey = 'app_language';
  
  Locale _locale = const Locale('zh'); // 默认中文
  
  Locale get locale => _locale;
  
  LanguageProvider() {
    _loadLanguage();
  }
  
  /// 从本地存储加载语言设置
  Future<void> _loadLanguage() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final languageCode = prefs.getString(_languageKey);
      
      if (languageCode != null) {
        _locale = Locale(languageCode);
        notifyListeners();
      }
    } catch (e) {
      debugPrint('加载语言设置失败: $e');
    }
  }
  
  /// 切换语言
  Future<void> setLocale(Locale locale) async {
    if (_locale == locale) return;
    
    _locale = locale;
    notifyListeners();
    
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setString(_languageKey, locale.languageCode);
    } catch (e) {
      debugPrint('保存语言设置失败: $e');
    }
  }
  
  /// 切换到中文
  Future<void> setChineseLanguage() async {
    await setLocale(const Locale('zh'));
  }
  
  /// 切换到英文
  Future<void> setEnglishLanguage() async {
    await setLocale(const Locale('en'));
  }
  
  /// 切换语言（在中英文之间切换）
  Future<void> toggleLanguage() async {
    if (_locale.languageCode == 'zh') {
      await setEnglishLanguage();
    } else {
      await setChineseLanguage();
    }
  }
  
  /// 检查当前是否为中文
  bool get isChineseLanguage => _locale.languageCode == 'zh';
  
  /// 检查当前是否为英文
  bool get isEnglishLanguage => _locale.languageCode == 'en';
}
