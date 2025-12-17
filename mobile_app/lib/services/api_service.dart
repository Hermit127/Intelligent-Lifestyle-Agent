import 'package:dio/dio.dart';
import 'package:flutter/foundation.dart';

import '../core/constants/api_constants.dart';

/// API 服务封装
class ApiService {
  static final ApiService _instance = ApiService._internal();
  factory ApiService() => _instance;
  
  late Dio _dio;
  String? _token;
  
  ApiService._internal() {
    _dio = Dio(BaseOptions(
      baseUrl: ApiConstants.baseUrl,
      connectTimeout: const Duration(seconds: 30),
      receiveTimeout: const Duration(seconds: 30),
      headers: {
        'Content-Type': 'application/json',
      },
    ));
    
    // 添加拦截器
    _dio.interceptors.add(InterceptorsWrapper(
      onRequest: (options, handler) {
        if (_token != null) {
          options.headers['Authorization'] = 'Bearer $_token';
        }
        debugPrint('🌐 请求: ${options.method} ${options.path}');
        return handler.next(options);
      },
      onResponse: (response, handler) {
        debugPrint('✅ 响应: ${response.statusCode} ${response.requestOptions.path}');
        return handler.next(response);
      },
      onError: (error, handler) {
        debugPrint('❌ 错误: ${error.response?.statusCode} ${error.message}');
        return handler.next(error);
      },
    ));
  }
  
  void setToken(String token) {
    _token = token;
  }
  
  // ===== 认证相关 =====
  
  Future<Map<String, dynamic>?> register({
    required String username,
    required String password,
    String? email,
  }) async {
    try {
      final response = await _dio.post(
        ApiConstants.register,
        data: {
          'username': username,
          'password': password,
          if (email != null) 'email': email,
        },
      );
      return response.data;
    } catch (e) {
      debugPrint('注册失败: $e');
      return null;
    }
  }
  
  Future<Map<String, dynamic>?> login({
    required String username,
    required String password,
  }) async {
    try {
      final response = await _dio.post(
        ApiConstants.login,
        data: {
          'username': username,
          'password': password,
        },
      );
      return response.data;
    } catch (e) {
      debugPrint('登录失败: $e');
      return null;
    }
  }
  
  // ===== 用户相关 =====
  
  Future<Map<String, dynamic>?> getUserProfile() async {
    try {
      final response = await _dio.get(ApiConstants.userProfile);
      return response.data;
    } catch (e) {
      debugPrint('获取用户档案失败: $e');
      return null;
    }
  }
  
  Future<Map<String, dynamic>?> updateUserProfile({
    String? nickname,
    String? avatarUrl,
    List<String>? allergies,
    List<String>? dietaryPreferences,
  }) async {
    try {
      final response = await _dio.put(
        ApiConstants.userProfile,
        data: {
          if (nickname != null) 'nickname': nickname,
          if (avatarUrl != null) 'avatar_url': avatarUrl,
          if (allergies != null) 'allergies': allergies,
          if (dietaryPreferences != null) 'dietary_preferences': dietaryPreferences,
        },
      );
      return response.data;
    } catch (e) {
      debugPrint('更新用户档案失败: $e');
      return null;
    }
  }
  
  Future<Map<String, dynamic>?> dailySignin() async {
    try {
      final response = await _dio.post(ApiConstants.userSignin);
      return response.data;
    } catch (e) {
      debugPrint('签到失败: $e');
      return null;
    }
  }
  
  // ===== Token 相关 =====
  
  Future<Map<String, dynamic>?> getTokenBalance() async {
    try {
      final response = await _dio.get(ApiConstants.tokenBalance);
      return response.data;
    } catch (e) {
      debugPrint('获取 Token 余额失败: $e');
      return null;
    }
  }
  
  Future<List<dynamic>?> getTokenRecords({int limit = 20}) async {
    try {
      final response = await _dio.get(
        ApiConstants.tokenRecords,
        queryParameters: {'limit': limit},
      );
      return response.data;
    } catch (e) {
      debugPrint('获取 Token 记录失败: $e');
      return null;
    }
  }
  
  // ===== 餐饮相关 =====
  
  Future<Map<String, dynamic>?> recognizeMenu({
    required String imageBase64,
    List<String>? userTags,
  }) async {
    try {
      final response = await _dio.post(
        ApiConstants.menuRecognize,
        data: {
          'image_base64': imageBase64,
          if (userTags != null) 'user_tags': userTags,
        },
      );
      return response.data;
    } catch (e) {
      debugPrint('菜单识别失败: $e');
      return null;
    }
  }
  
  Future<List<dynamic>?> getDiningHistory({int limit = 10}) async {
    try {
      final response = await _dio.get(
        ApiConstants.diningHistory,
        queryParameters: {'limit': limit},
      );
      return response.data;
    } catch (e) {
      debugPrint('获取餐饮历史失败: $e');
      return null;
    }
  }
  
  // ===== 旅游相关 =====
  
  Future<Map<String, dynamic>?> createTravelPlan({
    String? voiceInput,
    String? textInput,
    String? destination,
    DateTime? startDate,
    DateTime? endDate,
    List<String>? preferences,
  }) async {
    try {
      final response = await _dio.post(
        ApiConstants.travelPlan,
        data: {
          if (voiceInput != null) 'voice_input': voiceInput,
          if (textInput != null) 'text_input': textInput,
          if (destination != null) 'destination': destination,
          if (startDate != null) 'start_date': startDate.toIso8601String().split('T')[0],
          if (endDate != null) 'end_date': endDate.toIso8601String().split('T')[0],
          if (preferences != null) 'preferences': preferences,
        },
      );
      return response.data;
    } catch (e) {
      debugPrint('创建旅游规划失败: $e');
      return null;
    }
  }
  
  Future<List<dynamic>?> getTravelHistory({int limit = 10}) async {
    try {
      final response = await _dio.get(
        ApiConstants.travelHistory,
        queryParameters: {'limit': limit},
      );
      return response.data;
    } catch (e) {
      debugPrint('获取旅游历史失败: $e');
      return null;
    }
  }
}

