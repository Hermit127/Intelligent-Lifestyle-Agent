import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:provider/provider.dart';

import '../../providers/auth_provider.dart';
import '../../providers/ui_settings_provider.dart';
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
import '../../widgets/app_shell_backdrop.dart';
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
          builder: (context, state, child) {
            final baseTheme = Theme.of(context);
            final cardOpacity = context.watch<UiSettingsProvider>().cardOpacity;
            const primaryText = Color(0xFF1C1C1E);
            const secondaryText = Color(0xFF636366);
            const accentBlue = Color(0xFF007AFF);
            final shellTheme = baseTheme.copyWith(
              scaffoldBackgroundColor: Colors.transparent,
              textTheme: baseTheme.textTheme.apply(
                bodyColor: primaryText,
                displayColor: primaryText,
              ),
              iconTheme: const IconThemeData(color: secondaryText),
              appBarTheme: baseTheme.appBarTheme.copyWith(
                backgroundColor: Colors.white.withValues(alpha: (cardOpacity * 0.40).clamp(0.12, 0.42)),
                foregroundColor: primaryText,
                elevation: 0,
                surfaceTintColor: Colors.transparent,
              ),
              dialogTheme: baseTheme.dialogTheme.copyWith(
                backgroundColor: Colors.white.withValues(alpha: 0.88),
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(22),
                ),
              ),
              cardTheme: baseTheme.cardTheme.copyWith(
                color: Colors.white.withValues(alpha: cardOpacity),
                elevation: 0,
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(22),
                  side: BorderSide(
                    color: Colors.white.withValues(alpha: (cardOpacity * 0.8).clamp(0.00, 0.60)),
                    width: 0.8,
                  ),
                ),
              ),
              inputDecorationTheme: baseTheme.inputDecorationTheme.copyWith(
                filled: true,
                fillColor: Colors.white.withValues(alpha: (cardOpacity * 0.65).clamp(0.28, 0.70)),
                hintStyle: const TextStyle(color: secondaryText),
                border: OutlineInputBorder(
                  borderRadius: BorderRadius.circular(14),
                  borderSide: BorderSide(color: Colors.white.withValues(alpha: 0.50)),
                ),
                enabledBorder: OutlineInputBorder(
                  borderRadius: BorderRadius.circular(14),
                  borderSide: BorderSide(color: Colors.white.withValues(alpha: 0.48)),
                ),
                focusedBorder: OutlineInputBorder(
                  borderRadius: BorderRadius.circular(14),
                  borderSide: const BorderSide(color: accentBlue, width: 1.2),
                ),
              ),
              chipTheme: baseTheme.chipTheme.copyWith(
                backgroundColor: Colors.white.withValues(alpha: (cardOpacity * 0.55).clamp(0.25, 0.65)),
                selectedColor: Colors.white.withValues(alpha: (cardOpacity * 0.75).clamp(0.40, 0.80)),
                labelStyle: const TextStyle(color: primaryText, fontWeight: FontWeight.w600),
                side: BorderSide(color: Colors.white.withValues(alpha: 0.42)),
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(100),
                ),
              ),
              elevatedButtonTheme: ElevatedButtonThemeData(
                style: ElevatedButton.styleFrom(
                  backgroundColor: Colors.white.withValues(alpha: (cardOpacity * 0.55).clamp(0.30, 0.70)),
                  foregroundColor: primaryText,
                  shadowColor: Colors.transparent,
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(14),
                    side: BorderSide(color: Colors.white.withValues(alpha: 0.42)),
                  ),
                ),
              ),
            );

            return Stack(
              fit: StackFit.expand,
              alignment: Alignment.bottomRight,
              children: [
                Positioned.fill(child: AppShellBackdrop(location: state.matchedLocation)),
                Theme(data: shellTheme, child: child),
                const Positioned(
                  right: 20,
                  bottom: 24,
                  child: VoiceFab(),
                ),
              ],
            );
          },
          routes: [
            GoRoute(
              path: '/home',
              builder: (context, state) => HomeScreen(extra: state.extra),
            ),
            GoRoute(
              path: '/dining',
              builder: (context, state) {
                final extra = state.extra as Map<String, dynamic>?;
                return DiningScreen(
                  initialRestaurantName: extra?['restaurant_name'] as String?,
                );
              },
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
                final title = state.uri.queryParameters['title'] ?? 'Travel Plan Detail';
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
        ),
      ],
    );
  }
}

