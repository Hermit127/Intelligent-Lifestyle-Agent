import 'package:flutter/material.dart';
import 'package:geolocator/geolocator.dart';
import 'package:go_router/go_router.dart';
import 'package:provider/provider.dart';
import '../../providers/ui_settings_provider.dart';
import '../../services/api_service.dart';

/// 路线规划界面
class RouteScreen extends StatefulWidget {
  const RouteScreen({super.key});

  @override
  State<RouteScreen> createState() => _RouteScreenState();
}

class _RouteScreenState extends State<RouteScreen> {
  final _destinationController = TextEditingController();
  bool _isLoading = false;
  Map<String, dynamic>? _result;
  Position? _currentPosition;
  String _selectedMode = 'auto';

  final List<Map<String, dynamic>> _recentDestinations = [
    {'name': '西湖风景名胜区', 'time': '10分钟前'},
    {'name': '滨江龙湖天街', 'time': '昨天'},
  ];

  @override
  void initState() {
    super.initState();
    _getCurrentLocation();
  }

  @override
  void dispose() {
    _destinationController.dispose();
    super.dispose();
  }

  Future<void> _getCurrentLocation() async {
    try {
      LocationPermission permission = await Geolocator.checkPermission();
      if (permission == LocationPermission.denied) {
        permission = await Geolocator.requestPermission();
      }

      if (permission == LocationPermission.whileInUse ||
          permission == LocationPermission.always) {
        final position = await Geolocator.getCurrentPosition();
        if (!mounted) return;
        setState(() => _currentPosition = position);
      }
    } catch (e) {
      debugPrint('获取位置失败: $e');
    }
  }

  Future<void> _planRoute() async {
    if (_destinationController.text.trim().isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('请输入目的地')),
      );
      return;
    }

    if (_currentPosition == null) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('正在获取位置信息，请稍候...')),
      );
      await _getCurrentLocation();
      if (_currentPosition == null) {
        if (!mounted) return;
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('无法获取位置信息')),
        );
        return;
      }
    }

    const destLat = 39.9042;
    const destLng = 116.4074;

    if (!mounted) return;
    setState(() => _isLoading = true);

    try {
      final apiService = ApiService();
      final result = await apiService.planRoute(
        originLongitude: _currentPosition!.longitude,
        originLatitude: _currentPosition!.latitude,
        destinationLongitude: destLng,
        destinationLatitude: destLat,
        destinationName: _destinationController.text.trim(),
        transportMode: _selectedMode,
      );

      if (result != null && result['success'] == true) {
        if (!mounted) return;
        setState(() => _result = result);

        final dest = _destinationController.text.trim();
        if (_recentDestinations.every((d) => d['name'] != dest)) {
          setState(() {
            _recentDestinations.insert(0, {'name': dest, 'time': '刚刚'});
            if (_recentDestinations.length > 5) _recentDestinations.removeLast();
          });
        }
      } else {
        throw Exception('规划失败');
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('路线规划失败: $e')),
        );
      }
    } finally {
      if (!mounted) return;
      setState(() => _isLoading = false);
    }
  }

  // ────────── Style helpers ──────────

  static const _pageBg = Color(0xFFF0F4F8);
  static const _darkText = Color(0xFF1A2B3C);
  static const _labelText = Color(0xFF8E9BB5);
  static const _accentGreen = Color(0xFF34C759);

  List<BoxShadow> _neumorphicShadow({double intensity = 1.0}) => [
        BoxShadow(
          color: Colors.white.withValues(alpha: 0.8 * intensity),
          offset: const Offset(-4, -4),
          blurRadius: 10,
        ),
        BoxShadow(
          color: const Color(0xFFD1D9E6).withValues(alpha: 0.45 * intensity),
          offset: const Offset(4, 4),
          blurRadius: 10,
        ),
      ];

  Widget _buildSectionTitle(String title, Color barColor) {
    return Row(
      children: [
        Container(
          width: 4,
          height: 20,
          decoration: BoxDecoration(
            color: barColor,
            borderRadius: BorderRadius.circular(2),
          ),
        ),
        const SizedBox(width: 10),
        Text(
          title,
          style: const TextStyle(
            fontSize: 16,
            fontWeight: FontWeight.bold,
            color: _darkText,
          ),
        ),
      ],
    );
  }

  // ────────── Build ──────────

  @override
  Widget build(BuildContext context) {
    final cardOpacity = context.watch<UiSettingsProvider>().cardOpacity;
    return Scaffold(
      backgroundColor: _pageBg,
      body: SingleChildScrollView(
        padding: EdgeInsets.fromLTRB(
            20, MediaQuery.of(context).padding.top + 12, 20, 40),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            _buildTopNavBar(),
            const SizedBox(height: 20),
            _buildHeroCard(cardOpacity),
            const SizedBox(height: 24),
            _buildDestinationInput(),
            const SizedBox(height: 24),
            _buildTransportModes(),
            const SizedBox(height: 24),
            _buildPlanButton(),
            if (_result == null && _recentDestinations.isNotEmpty) ...[
              const SizedBox(height: 24),
              _buildRecentDestinations(),
            ],
            if (_result != null) ...[
              const SizedBox(height: 24),
              _buildResults(),
            ],
          ],
        ),
      ),
    );
  }

  // ────────── Top nav ──────────

  Widget _buildTopNavBar() {
    return Row(
      children: [
        GestureDetector(
          onTap: () => context.pop(),
          child: Container(
            width: 44,
            height: 44,
            decoration: BoxDecoration(
              color: const Color(0xFFEDF1F7),
              shape: BoxShape.circle,
              boxShadow: _neumorphicShadow(),
            ),
            child: const Icon(Icons.arrow_back_ios_new,
                size: 18, color: Color(0xFF3A4A5C)),
          ),
        ),
        const Expanded(
          child: Center(
            child: Text(
              '路线规划',
              style: TextStyle(
                fontSize: 18,
                fontWeight: FontWeight.bold,
                color: _darkText,
              ),
            ),
          ),
        ),
        const SizedBox(width: 44),
      ],
    );
  }

  // ────────── Hero card ──────────

  Widget _buildHeroCard(double cardOpacity) {
    return Container(
      decoration: BoxDecoration(
        color: const Color(0xFFEAEFF6)
            .withValues(alpha: cardOpacity.clamp(0.8, 1.0)),
        borderRadius: BorderRadius.circular(28),
        boxShadow: [
          BoxShadow(
            color: Colors.white.withValues(alpha: 0.85),
            offset: const Offset(-6, -6),
            blurRadius: 16,
          ),
          BoxShadow(
            color: const Color(0xFFCDD5E0).withValues(alpha: 0.5),
            offset: const Offset(6, 6),
            blurRadius: 16,
          ),
          BoxShadow(
            color: const Color(0xFFD8DEE8).withValues(alpha: 0.25),
            offset: const Offset(0, 2),
            blurRadius: 6,
            spreadRadius: 1,
          ),
        ],
      ),
      padding: const EdgeInsets.symmetric(vertical: 36, horizontal: 24),
      child: Column(
        children: [
          Container(
            width: 100,
            height: 100,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              gradient: const LinearGradient(
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
                colors: [Color(0xFFF2F5FA), Color(0xFFE4E9F2)],
              ),
              border: Border.all(
                  color: Colors.white.withValues(alpha: 0.6), width: 3),
              boxShadow: [
                BoxShadow(
                  color: Colors.white.withValues(alpha: 0.9),
                  offset: const Offset(-4, -4),
                  blurRadius: 10,
                ),
                BoxShadow(
                  color: const Color(0xFFCCD3DF).withValues(alpha: 0.55),
                  offset: const Offset(4, 4),
                  blurRadius: 10,
                ),
                BoxShadow(
                  color: const Color(0xFFD0D8E4).withValues(alpha: 0.3),
                  offset: const Offset(0, 2),
                  blurRadius: 4,
                  spreadRadius: 2,
                ),
              ],
            ),
            child: Center(
              child: Container(
                width: 60,
                height: 60,
                decoration: BoxDecoration(
                  gradient: const LinearGradient(
                    colors: [Color(0xFF2C3E50), Color(0xFF1A252F)],
                    begin: Alignment.topLeft,
                    end: Alignment.bottomRight,
                  ),
                  borderRadius: BorderRadius.circular(18),
                  boxShadow: [
                    BoxShadow(
                      color: const Color(0xFF2C3E50).withValues(alpha: 0.45),
                      blurRadius: 18,
                      offset: const Offset(0, 8),
                      spreadRadius: -2,
                    ),
                    BoxShadow(
                      color: const Color(0xFF2C3E50).withValues(alpha: 0.2),
                      blurRadius: 6,
                      offset: const Offset(0, 2),
                    ),
                  ],
                ),
                child: const Icon(Icons.route, size: 30, color: Colors.white),
              ),
            ),
          ),
          const SizedBox(height: 24),
          const Text(
            '智能路线规划',
            style: TextStyle(
              fontSize: 20,
              fontWeight: FontWeight.bold,
              color: _darkText,
              letterSpacing: 0.5,
            ),
          ),
          const SizedBox(height: 10),
          const Text(
            '输入目的地，为您规划最佳出行路线',
            style: TextStyle(
              color: _labelText,
              fontSize: 14,
              height: 1.5,
            ),
            textAlign: TextAlign.center,
          ),
        ],
      ),
    );
  }

  // ────────── Destination input ──────────

  Widget _buildDestinationInput() {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        _buildSectionTitle('目的地', const Color(0xFF2C3E50)),
        const SizedBox(height: 14),
        Container(
          decoration: BoxDecoration(
            gradient: const LinearGradient(
              begin: Alignment.topLeft,
              end: Alignment.bottomRight,
              colors: [Color(0xFFEEF2F9), Color(0xFFE8EDF5)],
            ),
            borderRadius: BorderRadius.circular(22),
            border: Border.all(
                color: Colors.white.withValues(alpha: 0.5), width: 1.5),
            boxShadow: [
              BoxShadow(
                color: Colors.white.withValues(alpha: 0.8),
                offset: const Offset(-5, -5),
                blurRadius: 12,
              ),
              BoxShadow(
                color: const Color(0xFFCDD5E0).withValues(alpha: 0.5),
                offset: const Offset(5, 5),
                blurRadius: 12,
              ),
            ],
          ),
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 6),
          child: Row(
            children: [
              const Icon(Icons.location_on_outlined,
                  color: _labelText, size: 22),
              const SizedBox(width: 10),
              Expanded(
                child: TextField(
                  controller: _destinationController,
                  style: const TextStyle(
                      fontSize: 15, color: _darkText),
                  decoration: const InputDecoration(
                    hintText: '您想去哪里？',
                    hintStyle:
                        TextStyle(color: Color(0xFFABB8CC), fontSize: 15),
                    border: InputBorder.none,
                    contentPadding:
                        EdgeInsets.symmetric(vertical: 14),
                  ),
                  onSubmitted: (_) => _planRoute(),
                ),
              ),
              const SizedBox(width: 8),
              GestureDetector(
                onTap: _planRoute,
                child: Container(
                  width: 44,
                  height: 44,
                  decoration: BoxDecoration(
                    color: const Color(0xFFF0F3F9),
                    borderRadius: BorderRadius.circular(14),
                    boxShadow: [
                      BoxShadow(
                        color: Colors.white.withValues(alpha: 0.7),
                        offset: const Offset(-2, -2),
                        blurRadius: 4,
                      ),
                      BoxShadow(
                        color: const Color(0xFFD1D9E6).withValues(alpha: 0.3),
                        offset: const Offset(2, 2),
                        blurRadius: 4,
                      ),
                    ],
                  ),
                  child: const Icon(Icons.search,
                      color: Color(0xFF5B7FFF), size: 22),
                ),
              ),
            ],
          ),
        ),
      ],
    );
  }

  // ────────── Transport modes ──────────

  Widget _buildTransportModes() {
    final modes = [
      ('auto', '智能推荐', Icons.auto_awesome),
      ('walking', '步行', Icons.directions_walk),
      ('bicycling', '骑行', Icons.directions_bike),
      ('transit', '公交', Icons.directions_transit),
      ('driving', '驾车', Icons.directions_car),
    ];

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        _buildSectionTitle('出行方式', _accentGreen),
        const SizedBox(height: 14),
        Wrap(
          spacing: 10,
          runSpacing: 10,
          children: modes.map((m) {
            final isSelected = _selectedMode == m.$1;
            return GestureDetector(
              onTap: () => setState(() => _selectedMode = m.$1),
              child: AnimatedContainer(
                duration: const Duration(milliseconds: 180),
                padding:
                    const EdgeInsets.symmetric(horizontal: 18, vertical: 10),
                decoration: BoxDecoration(
                  gradient: isSelected
                      ? const LinearGradient(
                          colors: [Color(0xFF4CD964), Color(0xFF34C759)])
                      : null,
                  color: isSelected ? null : const Color(0xFFEDF1F7),
                  borderRadius: BorderRadius.circular(22),
                  boxShadow: isSelected
                      ? [
                          BoxShadow(
                            color: _accentGreen.withValues(alpha: 0.35),
                            blurRadius: 12,
                            offset: const Offset(0, 4),
                          ),
                        ]
                      : _neumorphicShadow(intensity: 0.5),
                ),
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Icon(m.$3,
                        size: 20,
                        color:
                            isSelected ? Colors.white : const Color(0xFF6B7A8D)),
                    const SizedBox(width: 6),
                    Text(
                      m.$2,
                      style: TextStyle(
                        fontSize: 14,
                        fontWeight:
                            isSelected ? FontWeight.w700 : FontWeight.w500,
                        color: isSelected
                            ? Colors.white
                            : const Color(0xFF3A4A5C),
                      ),
                    ),
                  ],
                ),
              ),
            );
          }).toList(),
        ),
      ],
    );
  }

  // ────────── CTA button ──────────

  Widget _buildPlanButton() {
    return GestureDetector(
      onTap: _isLoading ? null : _planRoute,
      child: Container(
        height: 58,
        decoration: BoxDecoration(
          gradient: _isLoading
              ? LinearGradient(
                  colors: [Colors.grey.shade400, Colors.grey.shade500])
              : const LinearGradient(
                  colors: [Color(0xFF4CD964), Color(0xFF2AAE4A)],
                  begin: Alignment.centerLeft,
                  end: Alignment.centerRight,
                ),
          borderRadius: BorderRadius.circular(28),
          boxShadow: _isLoading
              ? []
              : [
                  BoxShadow(
                    color: _accentGreen.withValues(alpha: 0.4),
                    blurRadius: 16,
                    offset: const Offset(0, 6),
                  ),
                ],
        ),
        child: Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            if (_isLoading)
              const SizedBox(
                width: 22,
                height: 22,
                child: CircularProgressIndicator(
                  strokeWidth: 2.5,
                  valueColor: AlwaysStoppedAnimation<Color>(Colors.white),
                ),
              )
            else
              const Icon(Icons.navigation, color: Colors.white, size: 22),
            const SizedBox(width: 10),
            Text(
              _isLoading ? '规划中...' : '开始规划',
              style: const TextStyle(
                color: Colors.white,
                fontSize: 17,
                fontWeight: FontWeight.bold,
              ),
            ),
          ],
        ),
      ),
    );
  }

  // ────────── Recent destinations ──────────

  Widget _buildRecentDestinations() {
    return Container(
      decoration: BoxDecoration(
        color: const Color(0xFFEDF2F8),
        borderRadius: BorderRadius.circular(20),
        boxShadow: _neumorphicShadow(intensity: 0.7),
      ),
      padding: const EdgeInsets.all(20),
      child: Column(
        children: [
          Row(
            children: [
              const Icon(Icons.history, size: 20, color: _labelText),
              const SizedBox(width: 8),
              const Text('最近目的地',
                  style: TextStyle(
                    fontWeight: FontWeight.bold,
                    fontSize: 15,
                    color: _darkText,
                  )),
              const Spacer(),
              GestureDetector(
                onTap: () =>
                    setState(() => _recentDestinations.clear()),
                child: const Text('清除全部',
                    style: TextStyle(
                      fontSize: 13,
                      color: _labelText,
                    )),
              ),
            ],
          ),
          const SizedBox(height: 14),
          ...List.generate(_recentDestinations.length, (i) {
            final item = _recentDestinations[i];
            return Padding(
              padding: EdgeInsets.only(
                  bottom: i < _recentDestinations.length - 1 ? 10 : 0),
              child: GestureDetector(
                onTap: () {
                  _destinationController.text = item['name'] as String;
                  setState(() {});
                },
                child: Container(
                  width: double.infinity,
                  padding: const EdgeInsets.symmetric(
                      horizontal: 14, vertical: 14),
                  decoration: BoxDecoration(
                    color: const Color(0xFFF5F8FC),
                    borderRadius: BorderRadius.circular(14),
                    boxShadow: [
                      BoxShadow(
                        color:
                            const Color(0xFFD1D9E6).withValues(alpha: 0.2),
                        offset: const Offset(2, 2),
                        blurRadius: 4,
                      ),
                    ],
                  ),
                  child: Row(
                    children: [
                      const Icon(Icons.location_on_outlined,
                          size: 18, color: _labelText),
                      const SizedBox(width: 10),
                      Expanded(
                        child: Text(
                          item['name'] as String,
                          style: const TextStyle(
                            color: _darkText,
                            fontSize: 15,
                            fontWeight: FontWeight.w500,
                          ),
                        ),
                      ),
                      Icon(Icons.access_time,
                          size: 14,
                          color: _accentGreen.withValues(alpha: 0.6)),
                      const SizedBox(width: 4),
                      Text(item['time'] as String,
                          style: const TextStyle(
                            fontSize: 12,
                            color: _labelText,
                          )),
                    ],
                  ),
                ),
              ),
            );
          }),
        ],
      ),
    );
  }

  // ────────── Results ──────────

  Widget _buildResults() {
    final bestRoute = _result!['best_route'] as Map<String, dynamic>?;
    final alternativeRoutes =
        _result!['alternative_routes'] as List? ?? [];
    final destName = _result!['destination_name'] as String?;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        if (destName != null) ...[
          Container(
            padding: const EdgeInsets.all(16),
            decoration: BoxDecoration(
              color: const Color(0xFFF0FFF4),
              borderRadius: BorderRadius.circular(18),
              border: Border.all(
                  color: _accentGreen.withValues(alpha: 0.2)),
              boxShadow: _neumorphicShadow(intensity: 0.4),
            ),
            child: Row(
              children: [
                Container(
                  width: 40,
                  height: 40,
                  decoration: BoxDecoration(
                    color: _accentGreen.withValues(alpha: 0.12),
                    borderRadius: BorderRadius.circular(12),
                  ),
                  child:
                      const Icon(Icons.flag, color: _accentGreen, size: 22),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: Text(
                    '目的地: $destName',
                    style: const TextStyle(
                      fontSize: 15,
                      fontWeight: FontWeight.bold,
                      color: _darkText,
                    ),
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 16),
        ],

        if (bestRoute != null) ...[
          _buildSectionTitle('🎯 推荐路线', _accentGreen),
          const SizedBox(height: 12),
          _buildRouteCard(bestRoute, isBest: true),
        ],

        if (alternativeRoutes.isNotEmpty) ...[
          const SizedBox(height: 16),
          _buildSectionTitle('📋 备选路线', const Color(0xFF5B7FFF)),
          const SizedBox(height: 12),
          ...alternativeRoutes
              .map((r) => _buildRouteCard(r as Map<String, dynamic>)),
        ],
      ],
    );
  }

  Widget _buildRouteCard(Map<String, dynamic> routeRec,
      {bool isBest = false}) {
    final mode = routeRec['mode'] as String;
    final route = routeRec['route'] as Map<String, dynamic>;
    final reason = routeRec['recommendation_reason'] as String?;

    final distance = route['distance'] as int;
    final duration = route['duration'] as int;
    final routeType = route['route_type'] as String;

    IconData modeIcon = Icons.directions_walk;
    String modeName = '步行';
    Color modeColor = const Color(0xFF5B7FFF);

    switch (mode) {
      case 'walking':
        modeIcon = Icons.directions_walk;
        modeName = '步行';
        modeColor = const Color(0xFF5B7FFF);
        break;
      case 'bicycling':
        modeIcon = Icons.directions_bike;
        modeName = '骑行';
        modeColor = const Color(0xFFFFA726);
        break;
      case 'transit':
        modeIcon = Icons.directions_transit;
        modeName = '公交';
        modeColor = _accentGreen;
        break;
      case 'driving':
        modeIcon = Icons.directions_car;
        modeName = '驾车';
        modeColor = const Color(0xFFE74C5A);
        break;
    }

    return Container(
      margin: const EdgeInsets.only(bottom: 14),
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(
        gradient: LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: isBest
              ? [const Color(0xFFF5FFF7), const Color(0xFFECF9EF)]
              : [const Color(0xFFF2F5FB), const Color(0xFFECF0F7)],
        ),
        borderRadius: BorderRadius.circular(20),
        border: Border.all(
          color: isBest
              ? _accentGreen.withValues(alpha: 0.25)
              : Colors.white.withValues(alpha: 0.5),
          width: 1.2,
        ),
        boxShadow: [
          BoxShadow(
            color: Colors.white.withValues(alpha: 0.75),
            offset: const Offset(-4, -4),
            blurRadius: 10,
          ),
          BoxShadow(
            color: const Color(0xFFCDD5E0).withValues(alpha: 0.4),
            offset: const Offset(4, 4),
            blurRadius: 10,
          ),
        ],
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Container(
                width: 48,
                height: 48,
                decoration: BoxDecoration(
                  color: modeColor.withValues(alpha: 0.12),
                  borderRadius: BorderRadius.circular(14),
                ),
                child: Icon(modeIcon, color: modeColor, size: 26),
              ),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Text(modeName,
                            style: const TextStyle(
                              fontSize: 17,
                              fontWeight: FontWeight.bold,
                              color: _darkText,
                            )),
                        if (isBest) ...[
                          const SizedBox(width: 8),
                          Container(
                            padding: const EdgeInsets.symmetric(
                                horizontal: 10, vertical: 3),
                            decoration: BoxDecoration(
                              gradient: const LinearGradient(
                                  colors: [
                                    Color(0xFF4CD964),
                                    Color(0xFF34C759)
                                  ]),
                              borderRadius: BorderRadius.circular(12),
                            ),
                            child: const Text('推荐',
                                style: TextStyle(
                                    color: Colors.white,
                                    fontSize: 11,
                                    fontWeight: FontWeight.bold)),
                          ),
                        ],
                      ],
                    ),
                    const SizedBox(height: 4),
                    Text(
                      '${(distance / 1000).toStringAsFixed(1)}公里 · ${(duration / 60).toStringAsFixed(0)}分钟',
                      style: const TextStyle(
                          fontSize: 13, color: Color(0xFF6B7A8D)),
                    ),
                  ],
                ),
              ),
            ],
          ),
          if (reason != null) ...[
            const SizedBox(height: 14),
            Container(
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: modeColor.withValues(alpha: 0.06),
                borderRadius: BorderRadius.circular(14),
                border:
                    Border.all(color: modeColor.withValues(alpha: 0.12)),
              ),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Icon(Icons.lightbulb_outline,
                      size: 16, color: modeColor.withValues(alpha: 0.7)),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(reason,
                        style: const TextStyle(
                          fontSize: 13,
                          color: _darkText,
                          height: 1.4,
                        )),
                  ),
                ],
              ),
            ),
          ],
          if (routeType == 'transit') ...[
            const SizedBox(height: 10),
            _buildTransitInfo(route),
          ],
          if (routeType == 'driving') ...[
            const SizedBox(height: 10),
            _buildDrivingInfo(route),
          ],
        ],
      ),
    );
  }

  Widget _buildTransitInfo(Map<String, dynamic> route) {
    final walkDistance = route['walking_distance'] as int?;
    final cost = route['cost'] as double?;

    return Row(
      children: [
        if (walkDistance != null) ...[
          const Icon(Icons.directions_walk, size: 16, color: _labelText),
          const SizedBox(width: 4),
          Text('步行${(walkDistance / 1000).toStringAsFixed(1)}km',
              style: const TextStyle(fontSize: 12, color: _labelText)),
          const SizedBox(width: 16),
        ],
        if (cost != null) ...[
          const Icon(Icons.attach_money, size: 16, color: _labelText),
          const SizedBox(width: 4),
          Text('票价${cost.toStringAsFixed(1)}元',
              style: const TextStyle(fontSize: 12, color: _labelText)),
        ],
      ],
    );
  }

  Widget _buildDrivingInfo(Map<String, dynamic> route) {
    final trafficLights = route['traffic_lights'] as int?;
    final tolls = route['tolls'] as int?;

    return Row(
      children: [
        if (trafficLights != null && trafficLights > 0) ...[
          const Icon(Icons.traffic, size: 16, color: _labelText),
          const SizedBox(width: 4),
          Text('$trafficLights个红绿灯',
              style: const TextStyle(fontSize: 12, color: _labelText)),
          const SizedBox(width: 16),
        ],
        if (tolls != null && tolls > 0) ...[
          const Icon(Icons.toll, size: 16, color: _labelText),
          const SizedBox(width: 4),
          Text('过路费$tolls元',
              style: const TextStyle(fontSize: 12, color: _labelText)),
        ],
      ],
    );
  }
}
