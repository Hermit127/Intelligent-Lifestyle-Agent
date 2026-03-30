import 'dart:io';

import 'package:dio/dio.dart';
import 'package:flutter/foundation.dart';
import 'package:image_picker/image_picker.dart';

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
      connectTimeout: const Duration(seconds: 300),  // 增加到300秒（5分钟）
      receiveTimeout: const Duration(seconds: 300),  // 增加到300秒（5分钟）
      // Android 模拟器 + Docker Desktop 下偶发复用连接被中断，关闭持久连接可提升稳定性。
      persistentConnection: false,
      headers: {
        'Content-Type': 'application/json',
        'Connection': 'close',
      },
    ));
    
    _dio.interceptors.add(InterceptorsWrapper(
      onRequest: (options, handler) {
        if (_token != null) {
          options.headers['Authorization'] = 'Bearer $_token';
        }
        options.extra['_startTime'] = DateTime.now().millisecondsSinceEpoch;
        debugPrint('🌐 请求: ${options.method} ${options.path}');
        return handler.next(options);
      },
      onResponse: (response, handler) {
        final startMs = response.requestOptions.extra['_startTime'] as int?;
        final clientMs = startMs != null
            ? DateTime.now().millisecondsSinceEpoch - startMs
            : null;
        final serverMs = response.headers.value('X-Process-Time');
        final path = response.requestOptions.path;
        final status = response.statusCode;

        final buffer = StringBuffer('✅ 响应: $status $path');
        if (clientMs != null) buffer.write(' client=${clientMs}ms');
        if (serverMs != null) buffer.write(' server=${serverMs}ms');
        debugPrint(buffer.toString());

        const slowThresholdMs = 3000;
        if (clientMs != null && clientMs > slowThresholdMs) {
          debugPrint('⚠️ 慢请求: $path 耗时 ${clientMs}ms (阈值 ${slowThresholdMs}ms)');
        }

        return handler.next(response);
      },
      onError: (error, handler) async {
        final requestOptions = error.requestOptions;
        final retryCount = (requestOptions.extra['retry_count'] as int?) ?? 0;
        final message = (error.message ?? '').toLowerCase();
        final isTransientConnectionError =
            error.type == DioExceptionType.connectionError ||
            error.type == DioExceptionType.unknown;
        final isKnownIntermittent =
            message.contains('connection closed before full header was received') ||
            message.contains('connection refused') ||
            error.error is HttpException ||
            error.error is SocketException;

        if (isTransientConnectionError && isKnownIntermittent && retryCount < 1) {
          requestOptions.extra['retry_count'] = retryCount + 1;
          debugPrint('♻️ 瞬时网络抖动，重试一次: ${requestOptions.method} ${requestOptions.path}');
          await Future<void>.delayed(const Duration(milliseconds: 350));
          try {
            final response = await _dio.fetch<dynamic>(requestOptions);
            return handler.resolve(response);
          } catch (_) {
            // 重试失败则走原始错误输出
          }
        }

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
  
  /// 上传用户头像。使用 [ImagePicker] 获取的 [XFile]。
  Future<Map<String, dynamic>?> uploadAvatar(XFile imageFile) async {
    try {
      final bytes = await imageFile.readAsBytes();
      final name = imageFile.name;
      final ext = name.contains('.') ? name.split('.').last : 'jpg';
      final formData = FormData.fromMap({
        'file': MultipartFile.fromBytes(
          bytes,
          filename: 'avatar.$ext',
        ),
      });
      final response = await _dio.post(
        ApiConstants.userAvatar,
        data: formData,
      );
      return response.data;
    } catch (e) {
      debugPrint('上传头像失败: $e');
      return null;
    }
  }
  
  Future<Map<String, dynamic>?> deleteAvatar() async {
    try {
      final response = await _dio.delete(ApiConstants.userAvatar);
      return response.data;
    } catch (e) {
      debugPrint('删除头像失败: $e');
      return null;
    }
  }
  
  Future<Map<String, dynamic>?> dailySignin() async {
    try {
      final response = await _dio.post(ApiConstants.userSignin);
      return response.data;
    } on DioException catch (e) {
      debugPrint('签到失败: $e');
      // 如果是400错误，返回错误详情供上层处理
      if (e.response?.statusCode == 400) {
        return {
          'success': false,
          'message': e.response?.data['detail'] ?? 'Sign-in failed'
        };
      }
      return null;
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
    bool learningMode = false,
    String recommendationMode = "standard",
    List<String>? dailyStatus,  // 新增：当天状态
    String? mood,  // 新增：心情
    int? energyLevel,  // 新增：能量水平
    int? mealBudget,  // 新增：预算
    int? targetCalories,  // 新增：目标卡路里
  }) async {
    try {
      final response = await _dio.post(
        '${ApiConstants.menuRecognize}?learning_mode=$learningMode',
        data: {
          'image_base64': imageBase64,
          if (userTags != null) 'user_tags': userTags,
          'recommendation_mode': recommendationMode,
          if (dailyStatus != null && dailyStatus.isNotEmpty) 'daily_status': dailyStatus,
          if (mood != null) 'mood': mood,
          if (energyLevel != null) 'energy_level': energyLevel,
          if (mealBudget != null) 'meal_budget': mealBudget,
          if (targetCalories != null) 'target_calories': targetCalories,
        },
      );
      return response.data;
    } catch (e) {
      debugPrint('菜单识别失败: $e');
      rethrow;  // 抛出异常以便前端能正确处理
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

  Future<Map<String, dynamic>?> analyzeFoodPhoto({
    required String imageBase64,
    String? question,
    String currency = 'CNY',
  }) async {
    try {
      final response = await _dio.post(
        ApiConstants.foodPhotoAnalyze,
        data: {
          'image_base64': imageBase64,
          if (question != null && question.trim().isNotEmpty) 'question': question.trim(),
          'currency': currency,
        },
      );
      return response.data;
    } catch (e) {
      debugPrint('食物照片分析失败: $e');
      rethrow;
    }
  }
  
  // ===== 旅游相关 =====
  
  Future<Map<String, dynamic>?> createTravelPlan({
    String? voiceInput,
    String? textInput,
    String? destination,
    DateTime? startDate,
    DateTime? endDate,
    int? days,  // 新增：旅游天数
    List<String>? preferences,
    bool learningMode = false,
    String planType = "auto",  // auto/sunny/rainy/both
    String attractionMode = "standard",
  }) async {
    try {
      final response = await _dio.post(
        '${ApiConstants.travelPlan}?learning_mode=$learningMode',
        data: {
          if (voiceInput != null) 'voice_input': voiceInput,
          if (textInput != null) 'text_input': textInput,
          if (destination != null) 'destination': destination,
          if (startDate != null) 'start_date': startDate.toIso8601String().split('T')[0],
          if (endDate != null) 'end_date': endDate.toIso8601String().split('T')[0],
          if (days != null) 'days': days,  // 新增旅游天数
          if (preferences != null && preferences.isNotEmpty) 'preferences': preferences,
          'plan_type': planType,
          'attraction_mode': attractionMode,  // 新增景点推荐模式
        },
      );
      return response.data;
    } on DioException catch (e) {
      dynamic detail;
      if (e.response?.data is Map) {
        detail = (e.response!.data as Map)['detail'];
      }
      final status = e.response?.statusCode;
      if (status == 402) {
        throw Exception(detail?.toString() ?? 'Insufficient tokens, please sign in first');
      }
      throw Exception(detail?.toString() ?? 'Failed to create travel plan, please try again');
    } catch (e) {
      debugPrint('创建旅游规划失败: $e');
      rethrow;  // 抛出异常以便前端能正确处理错误信息
    }
  }
  
  // ===== 模板管理相关 =====
  
  Future<Map<String, dynamic>?> saveTemplate({
    required String templateName,
    required int planId,
  }) async {
    try {
      final response = await _dio.post(
        '/api/v1/templates/save',
        data: {
          'template_name': templateName,
          'plan_id': planId,
        },
      );
      return response.data;
    } catch (e) {
      debugPrint('保存模板失败: $e');
      return null;
    }
  }
  
  Future<List<dynamic>?> getMyTemplates() async {
    try {
      final response = await _dio.get('/api/v1/templates/list');
      return response.data as List;
    } catch (e) {
      debugPrint('获取模板失败: $e');
      return null;
    }
  }
  
  Future<Map<String, dynamic>?> applyTemplate({
    required int templateId,
  }) async {
    try {
      final response = await _dio.post(
        '/api/v1/templates/$templateId/apply',
      );
      return response.data;
    } catch (e) {
      debugPrint('应用模板失败: $e');
      return null;
    }
  }
  
  Future<Map<String, dynamic>?> deleteTemplate({
    required int templateId,
  }) async {
    try {
      final response = await _dio.delete(
        '/api/v1/templates/$templateId',
      );
      return response.data;
    } catch (e) {
      debugPrint('删除模板失败: $e');
      return null;
    }
  }
  
  Future<List<dynamic>?> getTravelHistory({int limit = 10}) async {
    try {
      debugPrint('📤 请求旅游规划历史 - limit: $limit');
      final response = await _dio.get(
        ApiConstants.travelHistory,
        queryParameters: {'limit': limit},
      );
      
      debugPrint('✅ 旅游规划历史响应: 状态码 ${response.statusCode}');
      if (response.statusCode == 200 && response.data is List) {
        debugPrint('📊 获取到 ${response.data.length} 条历史记录');
        return response.data as List<dynamic>;
      }
      debugPrint('⚠️ 响应格式异常');
      return null;
    } on DioException catch (e) {
      debugPrint('❌ 网络错误: ${e.type} - ${e.message}');
      if (e.response != null) {
        debugPrint('❌ 响应状态: ${e.response!.statusCode}');
        debugPrint('❌ 响应体: ${e.response!.data}');
      }
      return null;
    } catch (e) {
      debugPrint('❌ 获取旅游历史失败: $e');
      return null;
    }
  }
  
  Future<Map<String, dynamic>?> getTravelPlanDetail({required int planId}) async {
    try {
      final response = await _dio.get('/travel/$planId');
      debugPrint('DEBUG: 后端原始响应类型: ${response.data.runtimeType}');
      debugPrint('DEBUG: 后端原始响应内容: ${response.data}');
      return response.data;
    } on DioException catch (e) {
      if (e.response?.statusCode == 404) {
        debugPrint('⚠️ 旅行规划记录不存在，可能已删除。planId=$planId');
        return {'success': false, 'message': 'Plan record not found'};
      }
      debugPrint('获取旅游规划详情失败: ${e.message}');
      return null;
    } catch (e) {
      debugPrint('获取旅游规划详情失败: $e');
      return null;
    }
  }

  Future<Map<String, dynamic>?> markTravelPlanSavedLocally({required int planId}) async {
    try {
      final response = await _dio.put('/travel/$planId/save-locally');
      return response.data;
    } catch (e) {
      debugPrint('标记历史规划本地保存失败: $e');
      return null;
    }
  }

  Future<Map<String, dynamic>?> deleteTravelPlan({required int planId}) async {
    try {
      final response = await _dio.delete('/travel/$planId');
      return response.data;
    } catch (e) {
      debugPrint('删除历史规划失败: $e');
      return null;
    }
  }
  
  // ===== 健康档案和卡路里追踪 =====
  
  Future<Map<String, dynamic>?> getHealthProfile() async {
    try {
      final response = await _dio.get(ApiConstants.healthProfile);
      return response.data;
    } catch (e) {
      debugPrint('获取健康档案失败: $e');
      return null;
    }
  }
  
  Future<Map<String, dynamic>?> updateHealthProfile({
    int? heightCm,
    int? weightKg,
    String? gender,
    String? birthDate,
    String? activityLevel,
    int? targetCalories,
    List<String>? healthGoals,
    List<String>? medicalRestrictions,
    List<String>? forbiddenFoods,
  }) async {
    try {
      final response = await _dio.put(
        ApiConstants.healthProfile,
        data: {
          if (heightCm != null) 'height_cm': heightCm,
          if (weightKg != null) 'weight_kg': weightKg,
          if (gender != null) 'gender': gender,
          if (birthDate != null) 'birth_date': birthDate,
          if (activityLevel != null) 'activity_level': activityLevel,
          if (targetCalories != null) 'target_calories': targetCalories,
          if (healthGoals != null) 'health_goals': healthGoals,
          if (medicalRestrictions != null) 'medical_restrictions': medicalRestrictions,
          if (forbiddenFoods != null) 'forbidden_foods': forbiddenFoods,
        },
      );
      return response.data;
    } catch (e) {
      debugPrint('更新健康档案失败: $e');
      rethrow;
    }
  }
  
  Future<Map<String, dynamic>?> calculateCalories({
    required int heightCm,
    required int weightKg,
    required String gender,
    required int age,
    required String activityLevel,
    String? goal,
    List<String>? healthGoals,
    List<String>? medicalConditions,
    List<String>? dietaryPreferences,
    double? sleepHours,
    int? exerciseDaysPerWeek,
    String? stressLevel,
  }) async {
    try {
      final response = await _dio.post(
        ApiConstants.calorieCalculator,
        data: {
          'height_cm': heightCm,
          'weight_kg': weightKg,
          'gender': gender,
          'age': age,
          'activity_level': activityLevel,
          if (goal != null) 'goal': goal,
          if (healthGoals != null) 'health_goals': healthGoals,
          if (medicalConditions != null) 'medical_conditions': medicalConditions,
          if (dietaryPreferences != null) 'dietary_preferences': dietaryPreferences,
          if (sleepHours != null) 'sleep_hours': sleepHours,
          if (exerciseDaysPerWeek != null) 'exercise_days_per_week': exerciseDaysPerWeek,
          if (stressLevel != null) 'stress_level': stressLevel,
        },
      );
      return response.data;
    } catch (e) {
      debugPrint('计算卡路里失败: $e');
      return null;
    }
  }
  
  Future<Map<String, dynamic>?> getTodayCalories() async {
    try {
      final response = await _dio.get(ApiConstants.caloriesToday);
      return response.data;
    } catch (e) {
      debugPrint('获取今日卡路里失败: $e');
      return null;
    }
  }
  
  Future<Map<String, dynamic>?> trackCalories({
    required int consumedCalories,
    double? proteinG,
    double? carbsG,
    double? fatG,
  }) async {
    try {
      final response = await _dio.post(
        ApiConstants.caloriesTrack,
        data: {
          'consumed_calories': consumedCalories,
          if (proteinG != null) 'protein_g': proteinG,
          if (carbsG != null) 'carbs_g': carbsG,
          if (fatG != null) 'fat_g': fatG,
        },
      );
      return response.data;
    } catch (e) {
      debugPrint('追踪卡路里失败: $e');
      return null;
    }
  }

  Future<Map<String, dynamic>?> confirmMealRecord({
    required String mealType,
    required List<Map<String, dynamic>> dishes,
    String nutritionPrecision = 'estimated',
    String nutritionSource = 'manual',
    int? actualCost,
    String? notes,
  }) async {
    try {
      final response = await _dio.post(
        ApiConstants.mealsConfirm,
        data: {
          'meal_type': mealType,
          'dishes': dishes,
          'nutrition_precision': nutritionPrecision,
          'nutrition_source': nutritionSource,
          if (actualCost != null) 'actual_cost': actualCost,
          if (notes != null && notes.trim().isNotEmpty) 'notes': notes.trim(),
        },
      );
      return response.data;
    } catch (e) {
      debugPrint('记录餐食失败: $e');
      return null;
    }
  }
  
  // ===== 地图服务相关 =====
  
  /// 餐厅推荐
  Future<Map<String, dynamic>?> recommendRestaurants({
    required String userInput,
    required double longitude,
    required double latitude,
    int radius = 3000,
    int limit = 10,
  }) async {
    try {
      final response = await _dio.post(
        ApiConstants.restaurantRecommend,
        data: {
          'user_input': userInput,
          'user_location': {
            'longitude': longitude,
            'latitude': latitude,
          },
          'radius': radius,
          'limit': limit,
        },
      );
      return response.data;
    } catch (e) {
      debugPrint('餐厅推荐失败: $e');
      rethrow;
    }
  }
  
  /// 酒店推荐
  Future<Map<String, dynamic>?> recommendHotels({
    required String destination,
    required List<dynamic> itinerary,
    List<String>? userPreferences,
    double? minRating,
    int? maxPrice,
    int radius = 5000,
    int limit = 3,
  }) async {
    try {
      final response = await _dio.post(
        ApiConstants.hotelRecommend,
        data: {
          'destination': destination,
          'itinerary': itinerary,
          if (userPreferences != null) 'user_preferences': userPreferences,
          if (minRating != null) 'min_rating': minRating,
          if (maxPrice != null) 'max_price': maxPrice,
          'radius': radius,
          'limit': limit,
        },
      );
      return response.data;
    } catch (e) {
      debugPrint('酒店推荐失败: $e');
      rethrow;
    }
  }
  
  /// 路线规划
  Future<Map<String, dynamic>?> planRoute({
    required double originLongitude,
    required double originLatitude,
    required double destinationLongitude,
    required double destinationLatitude,
    String? destinationName,
    String transportMode = 'auto',
    String? city,
    List<String>? userPreferences,
  }) async {
    try {
      final response = await _dio.post(
        ApiConstants.routePlan,
        data: {
          'origin': {
            'longitude': originLongitude,
            'latitude': originLatitude,
          },
          'destination': {
            'longitude': destinationLongitude,
            'latitude': destinationLatitude,
          },
          if (destinationName != null) 'destination_name': destinationName,
          'transport_mode': transportMode,
          if (city != null) 'city': city,
          if (userPreferences != null) 'user_preferences': userPreferences,
        },
      );
      return response.data;
    } catch (e) {
      debugPrint('路线规划失败: $e');
      rethrow;
    }
  }
  
  /// 紧急服务推荐
  Future<Map<String, dynamic>?> recommendEmergencyServices({
    required String userInput,
    required double longitude,
    required double latitude,
    String? currentTime,
    int radius = 5000,
  }) async {
    try {
      final response = await _dio.post(
        ApiConstants.emergencyRecommend,
        data: {
          'user_input': userInput,
          'user_location': {
            'longitude': longitude,
            'latitude': latitude,
          },
          if (currentTime != null) 'current_time': currentTime,
          'radius': radius,
        },
      );
      return response.data;
    } catch (e) {
      debugPrint('紧急服务推荐失败: $e');
      rethrow;
    }
  }

  // ===== 语音助手 =====

  /// 上传音频文件，返回 { text, provider }。path 为录音文件路径。
  /// 出错时返回 { error, status_code } 以便 UI 展示后端 detail。
  Future<Map<String, dynamic>?> stt(String path) async {
    try {
      final formData = FormData.fromMap({
        'file': await MultipartFile.fromFile(
          path,
          filename: path.split(RegExp(r'[/\\]')).last,
        ),
      });
      final response = await _dio.post(
        ApiConstants.voiceStt,
        data: formData,
        options: Options(
          validateStatus: (s) => s != null && s < 600,
        ),
      );
      if (response.statusCode == null || response.statusCode! < 200 || response.statusCode! >= 300) {
        final detail = (response.data is Map) ? (response.data as Map)['detail'] : null;
        final errorText = (detail is String && detail.trim().isNotEmpty)
            ? detail.trim()
            : '语音识别请求失败（HTTP ${response.statusCode}）';
        debugPrint('语音识别失败: ${response.statusCode} $errorText');
        return {
          'error': errorText,
          'status_code': response.statusCode,
        };
      }
      final data = response.data;
      if (data is! Map<String, dynamic>) return null;
      if (data['text'] == null && data['provider'] == null) {
        final detail = data['detail'];
        debugPrint('语音识别错误: $detail');
        return {
          'error': detail?.toString() ?? '语音识别返回格式异常',
          'status_code': response.statusCode,
        };
      }
      return data;
    } catch (e) {
      debugPrint('语音转文字失败: $e');
      return null;
    }
  }

  /// 提交文本，返回 { success, intent, route, route_params, data, message }。
  Future<Map<String, dynamic>?> voiceAssistant({String? text}) async {
    try {
      final response = await _dio.post(
        ApiConstants.voiceAssistant,
        data: {'text': text ?? ''},
      );
      return response.data as Map<String, dynamic>?;
    } catch (e) {
      debugPrint('语音助手失败: $e');
      rethrow;
    }
  }

  // ==================== 偏好模式 ====================

  Future<Map<String, dynamic>> getPreferredMode() async {
    try {
      final response = await _dio.get(ApiConstants.preferredMode);
      return response.data as Map<String, dynamic>;
    } catch (e) {
      debugPrint('获取偏好模式失败: $e');
      return {'mode': 'standard', 'description': 'Standard'};
    }
  }

  Future<Map<String, dynamic>> updatePreferredMode(String mode) async {
    try {
      final response = await _dio.put(
        ApiConstants.preferredMode,
        data: {'mode': mode},
      );
      return response.data as Map<String, dynamic>;
    } catch (e) {
      debugPrint('更新偏好模式失败: $e');
      rethrow;
    }
  }
}

