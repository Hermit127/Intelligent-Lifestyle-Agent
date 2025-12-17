import 'package:flutter/foundation.dart';

import '../services/api_service.dart';
import '../models/user_profile.dart';

/// 用户信息状态管理
class UserProvider extends ChangeNotifier {
  UserProfile? _profile;
  bool _isLoading = false;
  
  UserProfile? get profile => _profile;
  bool get isLoading => _isLoading;
  
  final ApiService _apiService = ApiService();
  
  /// 加载用户档案
  Future<void> loadProfile() async {
    _isLoading = true;
    notifyListeners();
    
    try {
      final data = await _apiService.getUserProfile();
      if (data != null) {
        _profile = UserProfile.fromJson(data);
      }
    } catch (e) {
      debugPrint('加载用户档案失败: $e');
    } finally {
      _isLoading = false;
      notifyListeners();
    }
  }
  
  /// 更新用户档案
  Future<bool> updateProfile({
    String? nickname,
    String? avatarUrl,
    List<String>? allergies,
    List<String>? dietaryPreferences,
  }) async {
    _isLoading = true;
    notifyListeners();
    
    try {
      final data = await _apiService.updateUserProfile(
        nickname: nickname,
        avatarUrl: avatarUrl,
        allergies: allergies,
        dietaryPreferences: dietaryPreferences,
      );
      
      if (data != null) {
        _profile = UserProfile.fromJson(data);
        _isLoading = false;
        notifyListeners();
        return true;
      }
    } catch (e) {
      debugPrint('更新用户档案失败: $e');
    }
    
    _isLoading = false;
    notifyListeners();
    return false;
  }
  
  /// 每日签到
  Future<Map<String, dynamic>?> dailySignin() async {
    try {
      final result = await _apiService.dailySignin();
      if (result != null && result['success'] == true) {
        // 更新用户档案
        await loadProfile();
      }
      return result;
    } catch (e) {
      debugPrint('签到失败: $e');
      return null;
    }
  }
}

