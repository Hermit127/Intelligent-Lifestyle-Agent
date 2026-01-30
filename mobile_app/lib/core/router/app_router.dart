import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../providers/auth_provider.dart';
import '../../screens/splash_screen.dart';
import '../../screens/auth/login_screen.dart';
import '../../screens/auth/register_screen.dart';
import '../../screens/home/home_screen.dart';
import '../../screens/dining/dining_screen.dart';
import '../../screens/dining/calorie_calculator_screen.dart';
import '../../screens/travel/travel_screen.dart';
import '../../screens/user/user_center_screen.dart';
import '../../screens/user/profile_edit_screen.dart';
import '../../screens/user/health_profile_screen.dart';
import '../../screens/travel/travel_history_screen.dart';
import '../../screens/travel/travel_history_detail_screen.dart';
import '../../screens/map_services/restaurant_screen.dart';
import '../../screens/map_services/hotel_screen.dart';
import '../../screens/map_services/emergency_screen.dart';
import '../../screens/map_services/route_screen.dart';
import '../../widgets/voice_fab.dart';

/// 应用路由配置
class AppRouter {
  static GoRouter router(AuthProvider authProvider) {
    return GoRouter(
      initialLocation: '/splash',
      refreshListenable: authProvider,
      redirect: (context, state) {
        final isLoggedIn = authProvider.isAuthenticated;
        final isLoggingIn = state.matchedLocation == '/login' || 
                            state.matchedLocation == '/register';
        
        if (!isLoggedIn && !isLoggingIn && state.matchedLocation != '/splash') {
          return '/login';
        }
        
        if (isLoggedIn && isLoggingIn) {
          return '/home';
        }
        
        return null;
      },
      routes: [
        // 启动页
        GoRoute(
          path: '/splash',
          builder: (context, state) => const SplashScreen(),
        ),
        // 认证页面
        GoRoute(
          path: '/login',
          builder: (context, state) => const LoginScreen(),
        ),
        GoRoute(
          path: '/register',
          builder: (context, state) => const RegisterScreen(),
        ),
        // 已登录后的壳层：全局语音 FAB + 子路由
        ShellRoute(
          builder: (context, state, child) => Stack(
            alignment: Alignment.bottomRight,
            children: [
              child,
              const VoiceFab(),
            ],
          ),
          routes: [
            GoRoute(
              path: '/home',
              builder: (context, state) => HomeScreen(extra: state.extra),
            ),
            GoRoute(
              path: '/dining',
              builder: (context, state) => const DiningScreen(),
            ),
            GoRoute(
              path: '/dining/calculator',
              builder: (context, state) => const CalorieCalculatorScreen(),
            ),
            GoRoute(
              path: '/travel',
              builder: (context, state) => TravelScreen(extra: state.extra),
            ),
            GoRoute(
              path: '/travel/history',
              builder: (context, state) => const TravelHistoryScreen(),
            ),
            GoRoute(
              path: '/travel/history/:id',
              builder: (context, state) {
                final id = int.parse(state.pathParameters['id']!);
                final title = state.uri.queryParameters['title'] ?? '旅游规划详情';
                return TravelHistoryDetailScreen(planId: id, title: title);
              },
            ),
            GoRoute(
              path: '/user',
              builder: (context, state) => const UserCenterScreen(),
            ),
            GoRoute(
              path: '/user/edit',
              builder: (context, state) => const ProfileEditScreen(),
            ),
            GoRoute(
              path: '/user/health',
              builder: (context, state) => HealthProfileScreen(extra: state.extra),
            ),
          ],
        ),
        
        // 地图服务 - 餐厅推荐
        GoRoute(
          path: '/restaurant',
          builder: (context, state) => const RestaurantScreen(),
        ),
        
        // 地图服务 - 酒店推荐
        GoRoute(
          path: '/hotel-recommend',
          builder: (context, state) {
            final extra = state.extra as Map<String, dynamic>?;
            final destination = extra?['destination'] as String? ?? '';
            final itinerary = extra?['itinerary'] as List<dynamic>? ?? [];
            return HotelScreen(
              destination: destination,
              itinerary: itinerary,
            );
          },
        ),
        
        // 地图服务 - 紧急服务
        GoRoute(
          path: '/emergency',
          builder: (context, state) => const EmergencyScreen(),
        ),
        
        // 地图服务 - 路线规划
        GoRoute(
          path: '/route',
          builder: (context, state) => const RouteScreen(),
        ),
      ],
    );
  }
}

