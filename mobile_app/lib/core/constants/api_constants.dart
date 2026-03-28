/// API 常量配置
import 'package:flutter_dotenv/flutter_dotenv.dart';

import 'api_url_resolver_stub.dart'
    if (dart.library.io) 'api_url_resolver_io.dart' as url_resolver;

class ApiConstants {
  /// 基础 URL，按平台自动选择（Windows 本机用 localhost，Android 模拟器用 10.0.2.2）
  static String get baseUrl => url_resolver.resolveBaseUrl(dotenv.env);
  
  /// 静态资源根 URL（头像等），用于拼接 /static/... 路径
  static String get staticBaseUrl {
    final u = baseUrl;
    if (u.endsWith('/api/v1')) return u.replaceFirst(RegExp(r'/api/v1$'), '');
    return u;
  }
  
  // 认证相关
  static const String register = '/auth/register';
  static const String login = '/auth/login';
  
  // 用户相关
  static const String userProfile = '/user/profile';
  static const String userSignin = '/user/signin';
  static const String tokenBalance = '/user/token/balance';
  static const String tokenRecords = '/user/token/records';
  static const String userAvatar = '/user/avatar';
  
  // 餐饮相关
  static const String menuRecognize = '/dining/recognize';
  static const String foodPhotoAnalyze = '/dining/analyze-food-photo';
  static const String diningHistory = '/dining/history';
  
  // 旅游相关
  static const String travelPlan = '/travel/plan';
  static const String travelHistory = '/travel/history';
  
  // 健康档案和卡路里追踪
  static const String healthProfile = '/health/profile';
  static const String calorieCalculator = '/health/calculator';
  static const String caloriesToday = '/health/calories/today';
  static const String caloriesTrack = '/health/calories/track';
  static const String mealsConfirm = '/health/meals/confirm';
  
  // 地图服务相关
  static const String restaurantRecommend = '/map-services/restaurants/recommend';
  static const String hotelRecommend = '/map-services/hotels/recommend';
  static const String routePlan = '/map-services/routes/plan';
  static const String emergencyRecommend = '/map-services/emergency/recommend';

  // 偏好模式
  static const String preferredMode = '/user/preferred-mode';

  // 语音助手
  static const String voiceStt = '/voice/stt';
  static const String voiceAssistant = '/voice/assistant';

  // Token 计费
  static const int tokenMenuRecognition = 10;
  static const int tokenTravelPlanning = 50;
  static const int tokenDailySignin = 50;
  static const int tokenNewUserGift = 500;
}

