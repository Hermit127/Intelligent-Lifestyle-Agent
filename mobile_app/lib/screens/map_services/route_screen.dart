import 'package:flutter/material.dart';
import 'package:geolocator/geolocator.dart';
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

  final List<Map<String, dynamic>> _transportModes = [
    {'value': 'auto', 'label': '智能推荐', 'icon': Icons.auto_awesome},
    {'value': 'walking', 'label': '步行', 'icon': Icons.directions_walk},
    {'value': 'bicycling', 'label': '骑行', 'icon': Icons.directions_bike},
    {'value': 'transit', 'label': '公交', 'icon': Icons.directions_transit},
    {'value': 'driving', 'label': '驾车', 'icon': Icons.directions_car},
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
        setState(() {
          _currentPosition = position;
        });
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
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('无法获取位置信息')),
        );
        return;
      }
    }

    // 简化：使用固定目的地坐标（实际应该通过地址解析获取）
    // 这里示例：假设用户输入的是某个POI的坐标
    final destLat = 39.9042; // 示例：天安门
    final destLng = 116.4074;

    if (!mounted) return;
    setState(() {
      _isLoading = true;
    });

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
        setState(() {
          _result = result;
        });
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
      setState(() {
        _isLoading = false;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final cardOpacity = context.watch<UiSettingsProvider>().cardOpacity;
    return Scaffold(
      appBar: AppBar(
        title: const Text('路线规划'),
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            // 功能说明
            Container(
              padding: const EdgeInsets.all(20),
              decoration: BoxDecoration(
                color: const Color(0xFFE7F3FB).withValues(alpha: cardOpacity),
                borderRadius: BorderRadius.circular(16),
                border: Border.all(
                  color: Colors.white.withValues(alpha: (cardOpacity * 0.75).clamp(0.00, 0.62)),
                  width: 1.2,
                ),
              ),
              child: Column(
                children: [
                  const Icon(Icons.route, size: 48, color: Color(0xFF0F2B44)),
                  const SizedBox(height: 12),
                  const Text(
                    '智能路线规划',
                    style: TextStyle(fontSize: 20, fontWeight: FontWeight.bold),
                  ),
                  const SizedBox(height: 8),
                  Text(
                    '输入目的地，为您规划最佳出行路线',
                    style: const TextStyle(color: Color(0xFF1F4666)),
                    textAlign: TextAlign.center,
                  ),
                ],
              ),
            ),
            const SizedBox(height: 20),

            // 位置信息
            if (_currentPosition != null)
              Card(
                child: Padding(
                  padding: const EdgeInsets.all(12),
                  child: Row(
                    children: [
                      const Icon(Icons.my_location, color: Colors.green),
                      const SizedBox(width: 8),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            const Text(
                              '出发地',
                              style: TextStyle(fontSize: 12, color: Colors.grey),
                            ),
                            Text(
                              '当前位置 (${_currentPosition!.latitude.toStringAsFixed(4)}, ${_currentPosition!.longitude.toStringAsFixed(4)})',
                              style: const TextStyle(fontSize: 14),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            const SizedBox(height: 16),

            // 目的地输入
            TextField(
              controller: _destinationController,
              decoration: const InputDecoration(
                labelText: '目的地',
                hintText: '例如：故宫、天安门',
                prefixIcon: Icon(Icons.location_on),
                border: OutlineInputBorder(),
              ),
            ),
            const SizedBox(height: 16),

            // 出行方式选择
            const Text(
              '出行方式',
              style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold),
            ),
            const SizedBox(height: 12),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: _transportModes.map((mode) {
                final value = mode['value'] as String;
                final label = mode['label'] as String;
                final icon = mode['icon'] as IconData;
                final isSelected = _selectedMode == value;

                return FilterChip(
                  label: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Icon(icon, size: 18),
                      const SizedBox(width: 4),
                      Text(label),
                    ],
                  ),
                  selected: isSelected,
                  onSelected: (selected) {
                    if (selected) {
                      setState(() {
                        _selectedMode = value;
                      });
                    }
                  },
                  selectedColor: Colors.green.shade100,
                );
              }).toList(),
            ),
            const SizedBox(height: 20),

            // 规划按钮
            ElevatedButton.icon(
              onPressed: _isLoading ? null : _planRoute,
              icon: _isLoading
                  ? const SizedBox(
                      width: 20,
                      height: 20,
                      child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                    )
                  : const Icon(Icons.navigation),
              label: Text(_isLoading ? '规划中...' : '开始规划'),
              style: ElevatedButton.styleFrom(
                backgroundColor: Colors.green,
                padding: const EdgeInsets.symmetric(vertical: 16),
              ),
            ),

            // 结果展示
            if (_result != null) ...[
              const SizedBox(height: 24),
              _buildResults(),
            ],
          ],
        ),
      ),
    );
  }

  Widget _buildResults() {
    final bestRoute = _result!['best_route'] as Map<String, dynamic>?;
    final alternativeRoutes = _result!['alternative_routes'] as List? ?? [];
    final destName = _result!['destination_name'] as String?;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        // 目的地信息
        if (destName != null)
          Card(
            color: Colors.green.shade50,
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Row(
                children: [
                  const Icon(Icons.flag, color: Colors.green),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Text(
                      '目的地: $destName',
                      style: const TextStyle(fontSize: 16, fontWeight: FontWeight.bold),
                    ),
                  ),
                ],
              ),
            ),
          ),
        const SizedBox(height: 16),

        // 最佳路线
        if (bestRoute != null) ...[
          const Text(
            '🎯 推荐路线',
            style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
          ),
          const SizedBox(height: 12),
          _buildRouteCard(bestRoute, isBest: true),
        ],

        // 备选路线
        if (alternativeRoutes.isNotEmpty) ...[
          const SizedBox(height: 16),
          const Text(
            '📋 备选路线',
            style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
          ),
          const SizedBox(height: 12),
          ...alternativeRoutes.map((r) => _buildRouteCard(r as Map<String, dynamic>)),
        ],
      ],
    );
  }

  Widget _buildRouteCard(Map<String, dynamic> routeRec, {bool isBest = false}) {
    final mode = routeRec['mode'] as String;
    final route = routeRec['route'] as Map<String, dynamic>;
    final reason = routeRec['recommendation_reason'] as String?;
    
    final distance = route['distance'] as int;
    final duration = route['duration'] as int;
    final routeType = route['route_type'] as String;

    // 出行方式图标和名称
    IconData modeIcon = Icons.directions_walk;
    String modeName = '步行';
    Color modeColor = Colors.blue;

    switch (mode) {
      case 'walking':
        modeIcon = Icons.directions_walk;
        modeName = '步行';
        modeColor = Colors.blue;
        break;
      case 'bicycling':
        modeIcon = Icons.directions_bike;
        modeName = '骑行';
        modeColor = Colors.orange;
        break;
      case 'transit':
        modeIcon = Icons.directions_transit;
        modeName = '公交';
        modeColor = Colors.green;
        break;
      case 'driving':
        modeIcon = Icons.directions_car;
        modeName = '驾车';
        modeColor = Colors.red;
        break;
    }

    return Card(
      margin: const EdgeInsets.only(bottom: 12),
      color: isBest ? Colors.green.shade50 : null,
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Container(
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: modeColor.withOpacity(0.2),
                    borderRadius: BorderRadius.circular(12),
                  ),
                  child: Icon(modeIcon, color: modeColor, size: 28),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          Text(
                            modeName,
                            style: const TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
                          ),
                          if (isBest) ...[
                            const SizedBox(width: 8),
                            Container(
                              padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
                              decoration: BoxDecoration(
                                color: Colors.green,
                                borderRadius: BorderRadius.circular(12),
                              ),
                              child: const Text(
                                '推荐',
                                style: TextStyle(color: Colors.white, fontSize: 12),
                              ),
                            ),
                          ],
                        ],
                      ),
                      const SizedBox(height: 4),
                      Text(
                        '${(distance / 1000).toStringAsFixed(1)}公里 · ${(duration / 60).toStringAsFixed(0)}分钟',
                        style: TextStyle(fontSize: 14, color: Colors.grey.shade600),
                      ),
                    ],
                  ),
                ),
              ],
            ),
            if (reason != null) ...[
              const SizedBox(height: 12),
              Container(
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: modeColor.withOpacity(0.1),
                  borderRadius: BorderRadius.circular(8),
                ),
                child: Row(
                  children: [
                    Icon(Icons.lightbulb_outline, size: 16, color: modeColor),
                    const SizedBox(width: 8),
                    Expanded(child: Text(reason, style: const TextStyle(fontSize: 13))),
                  ],
                ),
              ),
            ],
            
            // 公交路线特殊信息
            if (routeType == 'transit') ...[
              const SizedBox(height: 8),
              _buildTransitInfo(route),
            ],
            
            // 驾车路线特殊信息
            if (routeType == 'driving') ...[
              const SizedBox(height: 8),
              _buildDrivingInfo(route),
            ],
          ],
        ),
      ),
    );
  }

  Widget _buildTransitInfo(Map<String, dynamic> route) {
    final walkDistance = route['walking_distance'] as int?;
    final cost = route['cost'] as double?;

    return Row(
      children: [
        if (walkDistance != null) ...[
          const Icon(Icons.directions_walk, size: 16, color: Colors.grey),
          const SizedBox(width: 4),
          Text('步行${(walkDistance / 1000).toStringAsFixed(1)}km', 
               style: const TextStyle(fontSize: 12, color: Colors.grey)),
          const SizedBox(width: 16),
        ],
        if (cost != null) ...[
          const Icon(Icons.attach_money, size: 16, color: Colors.grey),
          const SizedBox(width: 4),
          Text('票价${cost.toStringAsFixed(1)}元', 
               style: const TextStyle(fontSize: 12, color: Colors.grey)),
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
          const Icon(Icons.traffic, size: 16, color: Colors.grey),
          const SizedBox(width: 4),
          Text('$trafficLights个红绿灯', 
               style: const TextStyle(fontSize: 12, color: Colors.grey)),
          const SizedBox(width: 16),
        ],
        if (tolls != null && tolls > 0) ...[
          const Icon(Icons.toll, size: 16, color: Colors.grey),
          const SizedBox(width: 4),
          Text('过路费$tolls元', 
               style: const TextStyle(fontSize: 12, color: Colors.grey)),
        ],
      ],
    );
  }
}
