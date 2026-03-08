import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'package:go_router/go_router.dart';
import 'package:cached_network_image/cached_network_image.dart';

import '../../providers/user_provider.dart';
import '../../providers/token_provider.dart';
import '../../providers/language_provider.dart';
import '../../l10n/app_localizations.dart';
import '../../services/weather_service.dart';
import '../../core/constants/api_constants.dart';

/// 首页
class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key, this.extra});

  final Object? extra;

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  final WeatherService _weatherService = WeatherService();
  Map<String, dynamic>? _weatherData;
  bool _isLoadingWeather = false;

  int _appsTabIndex = 0;
  int _dashboardTabIndex = 0;
  int _topicTabIndex = 0;

  @override
  void initState() {
    super.initState();
    _loadData();
    _loadWeather();
  }

  Future<void> _loadData() async {
    final userProvider = context.read<UserProvider>();
    final tokenProvider = context.read<TokenProvider>();
    await Future.wait([
      userProvider.loadProfile(),
      tokenProvider.loadBalance(),
    ]);
  }

  Future<void> _handleRefresh() async {
    await Future.wait([
      _loadData(),
      _loadWeather(),
    ]);
  }

  Future<void> _loadWeather() async {
    if (!mounted) return;
    setState(() {
      _isLoadingWeather = true;
    });

    try {
      final weather = await _weatherService.getCurrentWeather();
      if (!mounted) return;
      setState(() {
        _weatherData = weather;
        _isLoadingWeather = false;
      });
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _isLoadingWeather = false;
      });
    }
  }

  String _getGreeting(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    final hour = DateTime.now().hour;
    if (hour < 6) {
      return l10n.greetingLateNight;
    } else if (hour < 12) {
      return l10n.greetingMorning;
    } else if (hour < 14) {
      return l10n.greetingNoon;
    } else if (hour < 18) {
      return l10n.greetingAfternoon;
    } else if (hour < 22) {
      return l10n.greetingEvening;
    } else {
      return l10n.greetingLateNight;
    }
  }

  bool _isZh(BuildContext context) {
    return Localizations.localeOf(context).languageCode == 'zh';
  }

  String _textByLocale(BuildContext context, String zh, String en) {
    return _isZh(context) ? zh : en;
  }

  String _formatDateText(BuildContext context) {
    final now = DateTime.now();
    final mm = now.month.toString().padLeft(2, '0');
    final dd = now.day.toString().padLeft(2, '0');
    if (_isZh(context)) {
      return '${now.year}年$mm月$dd日';
    }
    return '${now.year}-$mm-$dd';
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    final userProvider = context.watch<UserProvider>();
    final tokenProvider = context.watch<TokenProvider>();
    final languageProvider = context.watch<LanguageProvider>();
    final profile = userProvider.profile;

    return Scaffold(
      body: RefreshIndicator(
        onRefresh: _handleRefresh,
        child: SingleChildScrollView(
          physics: const AlwaysScrollableScrollPhysics(),
          child: Column(
            children: [
              _buildTopHero(
                context,
                l10n: l10n,
                profile: profile,
                tokenBalance: tokenProvider.balance,
                languageProvider: languageProvider,
              ),
              Transform.translate(
                offset: const Offset(0, -18),
                child: Container(
                  width: double.infinity,
                  decoration: BoxDecoration(
                    color: Theme.of(context).brightness == Brightness.dark
                        ? const Color(0xFF111827)
                        : Colors.white,
                    borderRadius: const BorderRadius.only(
                      topLeft: Radius.circular(26),
                      topRight: Radius.circular(26),
                    ),
                  ),
                  child: Padding(
                    padding: const EdgeInsets.fromLTRB(16, 18, 16, 28),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        _buildAppsPanel(context),
                        const SizedBox(height: 14),
                        _buildDashboardPanel(context),
                        const SizedBox(height: 14),
                        _buildTopicPanel(context),
                      ],
                    ),
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildTopHero(
    BuildContext context, {
    required AppLocalizations l10n,
    required dynamic profile,
    required int tokenBalance,
    required LanguageProvider languageProvider,
  }) {
    final theme = Theme.of(context);
    final displayName = profile?.nickname ?? profile?.username ?? l10n.user;

    return Container(
      width: double.infinity,
      decoration: BoxDecoration(
        gradient: LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: [
            theme.colorScheme.primary,
            theme.colorScheme.primary.withOpacity(0.82),
          ],
        ),
      ),
      child: SafeArea(
        bottom: false,
        child: Padding(
          padding: const EdgeInsets.fromLTRB(16, 10, 16, 34),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                _formatDateText(context),
                style: TextStyle(
                  color: Colors.white.withOpacity(0.85),
                  fontSize: 12,
                ),
              ),
              const SizedBox(height: 6),
              Row(
                children: [
                  GestureDetector(
                    onTap: () => context.push('/user'),
                    child: CircleAvatar(
                      radius: 22,
                      backgroundColor: Colors.white.withOpacity(0.2),
                      backgroundImage: profile?.avatarUrl != null &&
                              profile!.avatarUrl!.isNotEmpty
                          ? CachedNetworkImageProvider(
                              ApiConstants.staticBaseUrl + profile.avatarUrl!)
                          : null,
                      child: profile?.avatarUrl == null ||
                              profile!.avatarUrl!.isEmpty
                          ? Text(
                              displayName.toString().substring(0, 1).toUpperCase(),
                              style: const TextStyle(
                                color: Colors.white,
                                fontWeight: FontWeight.bold,
                              ),
                            )
                          : null,
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          l10n.hello(displayName),
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: const TextStyle(
                            color: Colors.white,
                            fontSize: 20,
                            fontWeight: FontWeight.w700,
                          ),
                        ),
                        const SizedBox(height: 2),
                        Text(
                          _getGreeting(context),
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: TextStyle(
                            color: Colors.white.withOpacity(0.9),
                            fontSize: 13,
                          ),
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(width: 8),
                  _buildTokenBadge(tokenBalance),
                  IconButton(
                    onPressed: () => _showLanguageDialog(context),
                    icon: Icon(
                      languageProvider.isChineseLanguage
                          ? Icons.language
                          : Icons.translate,
                      color: Colors.white,
                    ),
                    tooltip: l10n.switchLanguage,
                  ),
                ],
              ),
              const SizedBox(height: 14),
              _buildSearchBar(context),
              const SizedBox(height: 16),
              Row(
                children: [
                  Expanded(
                    child: _buildHeroQuickItem(
                      context,
                      icon: Icons.restaurant_menu,
                      label: l10n.intelligentDining,
                      onTap: () => context.push('/dining'),
                    ),
                  ),
                  Expanded(
                    child: _buildHeroQuickItem(
                      context,
                      icon: Icons.luggage,
                      label: l10n.intelligentTravel,
                      onTap: () => context.push('/travel'),
                    ),
                  ),
                  Expanded(
                    child: _buildHeroQuickItem(
                      context,
                      icon: Icons.route,
                      label: l10n.routePlanning,
                      onTap: () => context.push('/route'),
                    ),
                  ),
                  Expanded(
                    child: _buildHeroQuickItem(
                      context,
                      icon: Icons.person_outline,
                      label: l10n.userCenter,
                      onTap: () => context.push('/user'),
                    ),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildTokenBadge(int balance) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
      decoration: BoxDecoration(
        color: Colors.amber.withOpacity(0.18),
        borderRadius: BorderRadius.circular(20),
        border: Border.all(
          color: Colors.amber.withOpacity(0.35),
          width: 1.2,
        ),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          const Icon(Icons.bolt, size: 18, color: Colors.amber),
          const SizedBox(width: 4),
          Text(
            '$balance',
            style: const TextStyle(
              color: Colors.amber,
              fontWeight: FontWeight.bold,
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildSearchBar(BuildContext context) {
    final hint = _textByLocale(context, '输入内容', 'Search');
    return InkWell(
      onTap: () {
        final l10n = AppLocalizations.of(context)!;
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(l10n.searching)),
        );
      },
      borderRadius: BorderRadius.circular(14),
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 11),
        decoration: BoxDecoration(
          color: Colors.white,
          borderRadius: BorderRadius.circular(14),
          boxShadow: [
            BoxShadow(
              color: Colors.black.withOpacity(0.08),
              blurRadius: 10,
              offset: const Offset(0, 4),
            ),
          ],
        ),
        child: Row(
          children: [
            Expanded(
              child: Text(
                hint,
                style: TextStyle(
                  color: Colors.grey.shade500,
                  fontSize: 15,
                ),
              ),
            ),
            Icon(Icons.search, color: Theme.of(context).colorScheme.primary),
            const SizedBox(width: 10),
            Icon(
              Icons.qr_code_scanner_rounded,
              color: Theme.of(context).colorScheme.primary,
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildHeroQuickItem(
    BuildContext context, {
    required IconData icon,
    required String label,
    required VoidCallback onTap,
  }) {
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(12),
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 2),
        child: Column(
          children: [
            Icon(icon, color: Colors.white, size: 24),
            const SizedBox(height: 6),
            Text(
              label,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: TextStyle(
                color: Colors.white.withOpacity(0.95),
                fontSize: 12,
                fontWeight: FontWeight.w500,
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildAppsPanel(BuildContext context) {
    final tabs = [
      _textByLocale(context, '常用应用', 'Common'),
      _textByLocale(context, '最近使用', 'Recent'),
      _textByLocale(context, '我的收藏', 'Favorites'),
    ];

    final apps = switch (_appsTabIndex) {
      1 => _buildRecentApps(context),
      2 => _buildFavoriteApps(context),
      _ => _buildCommonApps(context),
    };

    return _buildPanelCard(
      context,
      tabs: tabs,
      selectedTab: _appsTabIndex,
      onTabChanged: (idx) => setState(() => _appsTabIndex = idx),
      child: GridView.builder(
        itemCount: apps.length,
        shrinkWrap: true,
        physics: const NeverScrollableScrollPhysics(),
        gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
          crossAxisCount: 4,
          mainAxisSpacing: 14,
          crossAxisSpacing: 10,
          childAspectRatio: 0.85,
        ),
        itemBuilder: (context, index) {
          final app = apps[index];
          return InkWell(
            onTap: app.onTap,
            borderRadius: BorderRadius.circular(12),
            child: Column(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                Container(
                  width: 42,
                  height: 42,
                  decoration: BoxDecoration(
                    color: app.color.withOpacity(0.12),
                    borderRadius: BorderRadius.circular(12),
                  ),
                  child: Icon(app.icon, color: app.color, size: 22),
                ),
                const SizedBox(height: 8),
                Text(
                  app.label,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: const TextStyle(
                    fontSize: 12,
                    fontWeight: FontWeight.w500,
                  ),
                ),
              ],
            ),
          );
        },
      ),
    );
  }

  List<_HomeAppItem> _buildCommonApps(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    return [
      _HomeAppItem(
        icon: Icons.restaurant_menu,
        label: l10n.intelligentDining,
        color: Colors.orange,
        onTap: () => context.push('/dining'),
      ),
      _HomeAppItem(
        icon: Icons.luggage,
        label: l10n.intelligentTravel,
        color: Colors.blue,
        onTap: () => context.push('/travel'),
      ),
      _HomeAppItem(
        icon: Icons.calculate,
        label: l10n.calorieCalculator,
        color: Colors.green,
        onTap: () => context.push('/dining/calculator'),
      ),
      _HomeAppItem(
        icon: Icons.favorite,
        label: l10n.healthProfile,
        color: Colors.red,
        onTap: () => context.push('/user/health'),
      ),
      _HomeAppItem(
        icon: Icons.restaurant,
        label: l10n.nearbyRestaurants,
        color: Colors.deepOrange,
        onTap: () => context.push('/restaurant'),
      ),
      _HomeAppItem(
        icon: Icons.emergency,
        label: l10n.emergencyServices,
        color: Colors.red,
        onTap: () => context.push('/emergency'),
      ),
      _HomeAppItem(
        icon: Icons.person_outline,
        label: l10n.userCenter,
        color: Colors.indigo,
        onTap: () => context.push('/user'),
      ),
      _HomeAppItem(
        icon: Icons.calendar_today,
        label: l10n.dailySignin,
        color: Colors.purple,
        onTap: _handleSignin,
      ),
    ];
  }

  List<_HomeAppItem> _buildRecentApps(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    return [
      _HomeAppItem(
        icon: Icons.luggage,
        label: l10n.intelligentTravel,
        color: Colors.blue,
        onTap: () => context.push('/travel'),
      ),
      _HomeAppItem(
        icon: Icons.restaurant_menu,
        label: l10n.intelligentDining,
        color: Colors.orange,
        onTap: () => context.push('/dining'),
      ),
      _HomeAppItem(
        icon: Icons.restaurant,
        label: l10n.nearbyRestaurants,
        color: Colors.deepOrange,
        onTap: () => context.push('/restaurant'),
      ),
      _HomeAppItem(
        icon: Icons.person_outline,
        label: l10n.userCenter,
        color: Colors.indigo,
        onTap: () => context.push('/user'),
      ),
    ];
  }

  List<_HomeAppItem> _buildFavoriteApps(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    return [
      _HomeAppItem(
        icon: Icons.favorite,
        label: l10n.healthProfile,
        color: Colors.red,
        onTap: () => context.push('/user/health'),
      ),
      _HomeAppItem(
        icon: Icons.calculate,
        label: l10n.calorieCalculator,
        color: Colors.green,
        onTap: () => context.push('/dining/calculator'),
      ),
      _HomeAppItem(
        icon: Icons.emergency,
        label: l10n.emergencyServices,
        color: Colors.red,
        onTap: () => context.push('/emergency'),
      ),
      _HomeAppItem(
        icon: Icons.calendar_today,
        label: l10n.dailySignin,
        color: Colors.purple,
        onTap: _handleSignin,
      ),
    ];
  }

  Widget _buildDashboardPanel(BuildContext context) {
    final tabs = [
      _textByLocale(context, '我的看板', 'Dashboard'),
      _textByLocale(context, '我的日程', 'Schedule'),
      _textByLocale(context, '消息提醒', 'Alerts'),
    ];
    final tokenProvider = context.watch<TokenProvider>();

    return _buildPanelCard(
      context,
      tabs: tabs,
      selectedTab: _dashboardTabIndex,
      onTabChanged: (idx) => setState(() => _dashboardTabIndex = idx),
      child: switch (_dashboardTabIndex) {
        1 => _buildScheduleCard(context),
        2 => _buildAlertCard(context),
        _ => _buildDashboardSummary(context, tokenProvider.balance),
      },
    );
  }

  Widget _buildDashboardSummary(BuildContext context, int balance) {
    final l10n = AppLocalizations.of(context)!;
    final weather = _weatherData?['weather'] ?? l10n.unknown;
    final temperature = _weatherData?['temperature'] ?? '--';
    final weatherIcon = _weatherData == null ? '🌤️' : _weatherService.getWeatherIcon(weather);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            Text(
              _formatDateText(context),
              style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w600),
            ),
            const Spacer(),
            InkWell(
              onTap: _showWeatherDetailFromPanel,
              borderRadius: BorderRadius.circular(20),
              child: Container(
                padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                decoration: BoxDecoration(
                  color: Theme.of(context).colorScheme.primary.withOpacity(0.08),
                  borderRadius: BorderRadius.circular(20),
                ),
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Text(weatherIcon, style: const TextStyle(fontSize: 16)),
                    const SizedBox(width: 4),
                    Text(
                      '$temperature°',
                      style: TextStyle(
                        color: Theme.of(context).colorScheme.primary,
                        fontWeight: FontWeight.bold,
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ],
        ),
        const SizedBox(height: 10),
        Row(
          children: [
            Expanded(
              child: _buildMetricTile(
                context,
                icon: Icons.bolt,
                label: _textByLocale(context, '可用 Tokens', 'Available Tokens'),
                value: '$balance',
                color: Colors.amber,
              ),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: _buildMetricTile(
                context,
                icon: Icons.wb_sunny_outlined,
                label: _textByLocale(context, '当前天气', 'Weather'),
                value: weather,
                color: Theme.of(context).colorScheme.primary,
              ),
            ),
          ],
        ),
        const SizedBox(height: 12),
        SizedBox(
          width: double.infinity,
          child: ElevatedButton.icon(
            onPressed: _handleSignin,
            icon: const Icon(Icons.calendar_today),
            label: Text(_textByLocale(context, '今日签到', 'Daily Sign-in')),
            style: ElevatedButton.styleFrom(
              padding: const EdgeInsets.symmetric(vertical: 12),
            ),
          ),
        ),
      ],
    );
  }

  Widget _buildScheduleCard(BuildContext context) {
    return Column(
      children: [
        _buildActionRow(
          context,
          icon: Icons.history,
          title: _textByLocale(context, '查看旅游历史', 'Travel history'),
          onTap: () => context.push('/travel/history'),
        ),
        const Divider(height: 20),
        _buildActionRow(
          context,
          icon: Icons.favorite,
          title: _textByLocale(context, '健康档案更新', 'Health profile'),
          onTap: () => context.push('/user/health'),
        ),
        const Divider(height: 20),
        _buildActionRow(
          context,
          icon: Icons.calculate,
          title: _textByLocale(context, '卡路里计算', 'Calorie calculator'),
          onTap: () => context.push('/dining/calculator'),
        ),
      ],
    );
  }

  Widget _buildAlertCard(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    final messages = [
      _textByLocale(context, '每日签到可获得 Tokens 奖励', 'Daily sign-in gives token reward'),
      _textByLocale(context, '智能出行支持天气双方案', 'Travel supports weather-based dual plans'),
      _textByLocale(context, '可在个人中心查看全部记录', 'View full records in user center'),
    ];
    return Column(
      children: [
        for (int i = 0; i < messages.length; i++) ...[
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Icon(Icons.notifications, size: 18, color: Theme.of(context).colorScheme.primary),
              const SizedBox(width: 8),
              Expanded(
                child: Text(
                  messages[i],
                  style: TextStyle(color: Colors.grey.shade700, height: 1.4),
                ),
              ),
            ],
          ),
          if (i != messages.length - 1) const SizedBox(height: 10),
        ],
        const SizedBox(height: 12),
        Align(
          alignment: Alignment.centerRight,
          child: TextButton(
            onPressed: () => context.push('/user'),
            child: Text(_textByLocale(context, '查看更多', 'View more')),
          ),
        ),
        Text(
          l10n.quickTools,
          style: TextStyle(color: Colors.grey.shade500, fontSize: 12),
        ),
      ],
    );
  }

  Widget _buildMetricTile(
    BuildContext context, {
    required IconData icon,
    required String label,
    required String value,
    required Color color,
  }) {
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: color.withOpacity(0.08),
        borderRadius: BorderRadius.circular(12),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(icon, size: 18, color: color),
          const SizedBox(height: 6),
          Text(
            label,
            style: TextStyle(fontSize: 12, color: Colors.grey.shade700),
          ),
          const SizedBox(height: 4),
          Text(
            value,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: TextStyle(
              fontSize: 16,
              fontWeight: FontWeight.bold,
              color: color,
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildActionRow(
    BuildContext context, {
    required IconData icon,
    required String title,
    required VoidCallback onTap,
  }) {
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(10),
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 2),
        child: Row(
          children: [
            Container(
              width: 34,
              height: 34,
              decoration: BoxDecoration(
                color: Theme.of(context).colorScheme.primary.withOpacity(0.1),
                borderRadius: BorderRadius.circular(10),
              ),
              child: Icon(icon, size: 18, color: Theme.of(context).colorScheme.primary),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: Text(
                title,
                style: const TextStyle(fontWeight: FontWeight.w500),
              ),
            ),
            const Icon(Icons.arrow_forward_ios, size: 14),
          ],
        ),
      ),
    );
  }

  Widget _buildTopicPanel(BuildContext context) {
    final tabs = [
      _textByLocale(context, '专题服务', 'Highlights'),
      _textByLocale(context, '学习洞察', 'Insights'),
      _textByLocale(context, '通知公告', 'Notices'),
    ];
    return _buildPanelCard(
      context,
      tabs: tabs,
      selectedTab: _topicTabIndex,
      onTabChanged: (idx) => setState(() => _topicTabIndex = idx),
      child: switch (_topicTabIndex) {
        1 => _buildInsightContent(context),
        2 => _buildNoticeContent(context),
        _ => _buildHighlightBanner(context),
      },
    );
  }

  Widget _buildHighlightBanner(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    return InkWell(
      onTap: () => context.push('/travel'),
      borderRadius: BorderRadius.circular(16),
      child: Container(
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(
          gradient: LinearGradient(
            begin: Alignment.topLeft,
            end: Alignment.bottomRight,
            colors: [
              Theme.of(context).colorScheme.primary,
              Theme.of(context).colorScheme.primary.withOpacity(0.78),
            ],
          ),
          borderRadius: BorderRadius.circular(16),
        ),
        child: Row(
          children: [
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    _textByLocale(context, '智能出行专题', 'Smart Travel Topic'),
                    style: const TextStyle(
                      color: Colors.white,
                      fontSize: 18,
                      fontWeight: FontWeight.bold,
                    ),
                  ),
                  const SizedBox(height: 6),
                  Text(
                    _textByLocale(context, '查看详情', 'See details'),
                    style: TextStyle(color: Colors.white.withOpacity(0.9)),
                  ),
                  const SizedBox(height: 8),
                  Text(
                    l10n.describeTravelNeedsDesc,
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                    style: TextStyle(
                      color: Colors.white.withOpacity(0.9),
                      fontSize: 12,
                      height: 1.3,
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(width: 12),
            Container(
              width: 64,
              height: 64,
              decoration: BoxDecoration(
                color: Colors.white.withOpacity(0.18),
                borderRadius: BorderRadius.circular(18),
              ),
              child: const Icon(Icons.auto_awesome, size: 34, color: Colors.white),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildInsightContent(BuildContext context) {
    final chips = [
      _textByLocale(context, '健康优先', 'Health first'),
      _textByLocale(context, '预算友好', 'Budget friendly'),
      _textByLocale(context, '效率优先', 'Efficiency'),
    ];
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Wrap(
          spacing: 8,
          runSpacing: 8,
          children: chips
              .map(
                (chip) => Chip(
                  label: Text(chip),
                  backgroundColor: Theme.of(context).colorScheme.primary.withOpacity(0.08),
                  side: BorderSide(
                    color: Theme.of(context).colorScheme.primary.withOpacity(0.2),
                  ),
                ),
              )
              .toList(),
        ),
        const SizedBox(height: 10),
        Text(
          _textByLocale(
            context,
            '系统会根据你的使用习惯持续优化推荐内容，保持配色统一的同时提升信息层级和可读性。',
            'Recommendations keep adapting to your usage while preserving the same color system.',
          ),
          style: TextStyle(color: Colors.grey.shade700, height: 1.4),
        ),
      ],
    );
  }

  Widget _buildNoticeContent(BuildContext context) {
    final notices = [
      _textByLocale(context, '语音助手支持更复杂指令输入', 'Voice assistant supports richer commands'),
      _textByLocale(context, '旅游规划新增天气双方案能力', 'Travel planning adds dual weather plans'),
      _textByLocale(context, '餐饮分析支持手动输入菜品', 'Dining analysis supports manual dish input'),
    ];
    return Column(
      children: [
        for (final notice in notices)
          Container(
            margin: const EdgeInsets.only(bottom: 8),
            padding: const EdgeInsets.all(10),
            decoration: BoxDecoration(
              color: Colors.grey.shade100,
              borderRadius: BorderRadius.circular(10),
            ),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Icon(
                  Icons.fiber_manual_record,
                  size: 10,
                  color: Theme.of(context).colorScheme.primary,
                ),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(
                    notice,
                    style: TextStyle(color: Colors.grey.shade700),
                  ),
                ),
              ],
            ),
          ),
      ],
    );
  }

  Widget _buildPanelCard(
    BuildContext context, {
    required List<String> tabs,
    required int selectedTab,
    required ValueChanged<int> onTabChanged,
    required Widget child,
  }) {
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: Theme.of(context).brightness == Brightness.dark
            ? const Color(0xFF1F2937)
            : const Color(0xFFF8FAFC),
        borderRadius: BorderRadius.circular(18),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withOpacity(0.05),
            blurRadius: 10,
            offset: const Offset(0, 3),
          ),
        ],
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: List.generate(tabs.length, (index) {
              final isSelected = index == selectedTab;
              return InkWell(
                onTap: () => onTabChanged(index),
                borderRadius: BorderRadius.circular(18),
                child: AnimatedContainer(
                  duration: const Duration(milliseconds: 180),
                  padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 7),
                  decoration: BoxDecoration(
                    color: isSelected
                        ? Theme.of(context).colorScheme.primary.withOpacity(0.16)
                        : Colors.transparent,
                    borderRadius: BorderRadius.circular(18),
                  ),
                  child: Text(
                    tabs[index],
                    style: TextStyle(
                      fontWeight: isSelected ? FontWeight.bold : FontWeight.w500,
                      color: isSelected
                          ? Theme.of(context).colorScheme.primary
                          : Theme.of(context).textTheme.bodyMedium?.color,
                    ),
                  ),
                ),
              );
            }),
          ),
          const SizedBox(height: 12),
          child,
        ],
      ),
    );
  }

  Future<void> _handleSignin() async {
    final l10n = AppLocalizations.of(context)!;
    final userProvider = context.read<UserProvider>();
    final result = await userProvider.dailySignin();

    if (!mounted) return;
    if (result != null && result['success'] == true) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            l10n.signinSuccess(result['tokens_gained'], result['streak']),
          ),
        ),
      );
      context.read<TokenProvider>().loadBalance();
    } else {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(l10n.alreadySignedIn)),
      );
    }
  }

  void _showWeatherDetailFromPanel() {
    if (_weatherData == null) {
      _loadWeather();
      return;
    }
    _showWeatherDetail(context);
  }

  /// 显示天气详情
  void _showWeatherDetail(BuildContext context) {
    if (_weatherData == null) return;

    final l10n = AppLocalizations.of(context)!;
    showDialog(
      context: context,
      builder: (context) => AlertDialog(
        title: Row(
          children: [
            Text(_weatherService.getWeatherIcon(_weatherData!['weather'] ?? l10n.unknown)),
            const SizedBox(width: 8),
            Text('${_weatherData!['city']} ${l10n.weather}'),
          ],
        ),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            _buildWeatherRow(l10n.weather, _weatherData!['weather'] ?? l10n.unknown),
            _buildWeatherRow(l10n.temperature, '${_weatherData!['temperature']}°C'),
            _buildWeatherRow(l10n.humidity, '${_weatherData!['humidity']}%'),
            _buildWeatherRow(l10n.windDirection, _weatherData!['windDirection'] ?? l10n.unknown),
            _buildWeatherRow(l10n.windPower, '${_weatherData!['windPower']}'),
            const SizedBox(height: 8),
            Text(
              '${l10n.updateTime}: ${_weatherData!['reportTime']}',
              style: TextStyle(
                fontSize: 12,
                color: Colors.grey.shade600,
              ),
            ),
          ],
        ),
        actions: [
          TextButton(
            onPressed: () {
              Navigator.pop(context);
              _loadWeather();
            },
            child: Text(l10n.refresh),
          ),
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: Text(l10n.close),
          ),
        ],
      ),
    );
  }

  Widget _buildWeatherRow(String label, String value) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 4),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Text(
            label,
            style: TextStyle(
              color: Colors.grey.shade600,
              fontSize: 14,
            ),
          ),
          Text(
            value,
            style: const TextStyle(
              fontSize: 14,
              fontWeight: FontWeight.w500,
            ),
          ),
        ],
      ),
    );
  }

  /// 显示语言切换对话框
  void _showLanguageDialog(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    final languageProvider = context.read<LanguageProvider>();

    showDialog(
      context: context,
      builder: (BuildContext context) {
        return AlertDialog(
          title: Text(l10n.languageSettings),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              RadioListTile<String>(
                title: Text(l10n.chinese),
                value: 'zh',
                groupValue: languageProvider.locale.languageCode,
                onChanged: (value) {
                  languageProvider.setChineseLanguage();
                  Navigator.pop(context);
                },
              ),
              RadioListTile<String>(
                title: Text(l10n.english),
                value: 'en',
                groupValue: languageProvider.locale.languageCode,
                onChanged: (value) {
                  languageProvider.setEnglishLanguage();
                  Navigator.pop(context);
                },
              ),
            ],
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(context),
              child: Text(l10n.cancel),
            ),
          ],
        );
      },
    );
  }
}

class _HomeAppItem {
  const _HomeAppItem({
    required this.icon,
    required this.label,
    required this.color,
    required this.onTap,
  });

  final IconData icon;
  final String label;
  final Color color;
  final VoidCallback onTap;
}
