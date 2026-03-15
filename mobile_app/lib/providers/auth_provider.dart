import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../services/api_service.dart';

/// 认证状态管理
class AuthProvider extends ChangeNotifier {
  String? _token;
  int? _userId;
  bool _isLoading = false;
  
  bool get isAuthenticated => _token != null;
  String? get token => _token;
  int? get userId => _userId;
  bool get isLoading => _isLoading;
  
  final ApiService _apiService = ApiService();
  
  AuthProvider() {
    _loadToken();
  }
  
  /// 从本地加载 Token
  Future<void> _loadToken() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      _token = prefs.getString('access_token');
      _userId = prefs.getInt('user_id');
      
      if (_token != null) {
        _apiService.setToken(_token!);
      }
      
      notifyListeners();
    } catch (e) {
      debugPrint('加载 Token 失败: $e');
    }
  }
  
  /// 检查登录状态
  Future<bool> checkLoginStatus() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final token = _token ?? prefs.getString('access_token');
      
      if (token == null) {
        return false;
      }
      
      // 设置 token 并尝试获取用户信息验证
      _apiService.setToken(token);
      final userInfo = await _apiService
          .getUserProfile()
          .timeout(const Duration(seconds: 5), onTimeout: () => null);
      
      if (userInfo != null) {
        _token = token;
        _userId = userInfo['id'];
        notifyListeners();
        return true;
      }
      
      // Token 无效，清除本地存储
      await prefs.remove('access_token');
      await prefs.remove('user_id');
      return false;
    } catch (e) {
      debugPrint('检查登录状态失败: $e');
      return false;
    }
  }
  
  /// 注册
  Future<bool> register({
    required String username,
    required String password,
    String? email,
  }) async {
    _isLoading = true;
    notifyListeners();
    
    try {
      final response = await _apiService.register(
        username: username,
        password: password,
        email: email,
      );
      
      _isLoading = false;
      notifyListeners();
      
      return response != null;
    } catch (e) {
      _isLoading = false;
      notifyListeners();
      debugPrint('注册失败: $e');
      return false;
    }
  }
  
  /// 登录
  Future<bool> login({
    required String username,
    required String password,
  }) async {
    _isLoading = true;
    notifyListeners();
    
    try {
      final response = await _apiService.login(
        username: username,
        password: password,
      );
      
      if (response != null && response['access_token'] != null) {
        _token = response['access_token'];
        _apiService.setToken(_token!);
        
        // 保存到本地
        final prefs = await SharedPreferences.getInstance();
        await prefs.setString('access_token', _token!);
        
        // 获取用户信息
        try {
          final userInfo = await _apiService
              .getUserProfile()
              .timeout(const Duration(seconds: 3), onTimeout: () => null);
          if (userInfo != null) {
            _userId = userInfo['id'];
            await prefs.setInt('user_id', _userId!);
          }
        } catch (e) {
          debugPrint('登录后获取用户信息超时或失败: $e');
        }
        
        _isLoading = false;
        notifyListeners();
        return true;
      }
      
      _isLoading = false;
      notifyListeners();
      return false;
    } catch (e) {
      _isLoading = false;
      notifyListeners();
      debugPrint('登录失败: $e');
      return false;
    }
  }
  
  /// 登出
  Future<void> logout() async {
    _token = null;
    _userId = null;
    
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove('access_token');
    await prefs.remove('user_id');
    
    notifyListeners();
  }
}

