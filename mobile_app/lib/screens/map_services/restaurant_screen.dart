import 'package:flutter/material.dart';
import 'package:geolocator/geolocator.dart';
import '../../services/api_service.dart';

/// 餐厅推荐界面
class RestaurantScreen extends StatefulWidget {
  const RestaurantScreen({super.key});

  @override
  State<RestaurantScreen> createState() => _RestaurantScreenState();
}

class _RestaurantScreenState extends State<RestaurantScreen> {
  final _textController = TextEditingController();
  bool _isLoading = false;
  Map<String, dynamic>? _result;
  Position? _currentPosition;

  @override
  void initState() {
    super.initState();
    _getCurrentLocation();
  }

  @override
  void dispose() {
    _textController.dispose();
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
        setState(() {
          _currentPosition = position;
        });
      }
    } catch (e) {
      debugPrint('获取位置失败: $e');
    }
  }

  Future<void> _searchRestaurants() async {
    if (_textController.text.trim().isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('请输入您的饮食需求')),
      );
      return;
    }

    if (_currentPosition == null) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('无法获取位置信息')),
      );
      return;
    }

    setState(() {
      _isLoading = true;
    });

    try {
      final apiService = ApiService();
      final result = await apiService.recommendRestaurants(
        userInput: _textController.text.trim(),
        longitude: _currentPosition!.longitude,
        latitude: _currentPosition!.latitude,
      );

      if (result != null && result['success'] == true) {
        setState(() {
          _result = result;
        });
      } else {
        throw Exception('推荐失败');
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('推荐失败: $e')),
        );
      }
    } finally {
      setState(() {
        _isLoading = false;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('餐厅推荐'),
        backgroundColor: Colors.orange,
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
                gradient: LinearGradient(
                  colors: [Colors.orange.shade100, Colors.orange.shade50],
                ),
                borderRadius: BorderRadius.circular(16),
              ),
              child: Column(
                children: [
                  Icon(Icons.restaurant, size: 48, color: Colors.orange.shade700),
                  const SizedBox(height: 12),
                  const Text(
                    '智能餐厅推荐',
                    style: TextStyle(fontSize: 20, fontWeight: FontWeight.bold),
                  ),
                  const SizedBox(height: 8),
                  Text(
                    '告诉我您想吃什么，我会为您推荐附近合适的餐厅',
                    style: TextStyle(color: Colors.grey.shade700),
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
                      const Icon(Icons.location_on, color: Colors.green),
                      const SizedBox(width: 8),
                      Expanded(
                        child: Text(
                          '当前位置: ${_currentPosition!.latitude.toStringAsFixed(4)}, ${_currentPosition!.longitude.toStringAsFixed(4)}',
                          style: const TextStyle(fontSize: 14),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            const SizedBox(height: 16),

            // 输入框
            TextField(
              controller: _textController,
              maxLines: 3,
              decoration: const InputDecoration(
                labelText: '您的饮食需求',
                hintText: '例如：想吃火锅，预算100左右\n或者：清淡的餐厅，适合多人聚餐',
                border: OutlineInputBorder(),
              ),
            ),
            const SizedBox(height: 16),

            // 搜索按钮
            ElevatedButton.icon(
              onPressed: _isLoading ? null : _searchRestaurants,
              icon: _isLoading
                  ? const SizedBox(
                      width: 20,
                      height: 20,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Icon(Icons.search),
              label: Text(_isLoading ? '推荐中...' : '查找餐厅'),
              style: ElevatedButton.styleFrom(
                backgroundColor: Colors.orange,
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
    final restaurants = _result!['restaurants'] as List? ?? [];
    final summary = _result!['recommendation_summary'] as String?;
    final intent = _result!['intent'] as Map<String, dynamic>?;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        // 推荐摘要
        if (summary != null)
          Card(
            color: Colors.orange.shade50,
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Row(
                children: [
                  const Icon(Icons.lightbulb, color: Colors.orange),
                  const SizedBox(width: 12),
                  Expanded(child: Text(summary)),
                ],
              ),
            ),
          ),
        const SizedBox(height: 16),

        // 解析的意图
        if (intent != null) _buildIntentCard(intent),

        // 餐厅列表
        Text(
          '为您找到 ${restaurants.length} 家餐厅',
          style: const TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
        ),
        const SizedBox(height: 12),
        ...restaurants.map((r) => _buildRestaurantCard(r as Map<String, dynamic>)),
      ],
    );
  }

  Widget _buildIntentCard(Map<String, dynamic> intent) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Row(
              children: [
                Icon(Icons.psychology, size: 20),
                SizedBox(width: 8),
                Text('理解您的需求', style: TextStyle(fontWeight: FontWeight.bold)),
              ],
            ),
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                if (intent['cuisine_type'] != null)
                  Chip(
                    label: Text('菜系: ${intent['cuisine_type']}'),
                    avatar: const Icon(Icons.restaurant_menu, size: 18),
                  ),
                if (intent['taste_preference'] != null)
                  Chip(
                    label: Text('口味: ${_getTasteText(intent['taste_preference'])}'),
                    avatar: const Icon(Icons.local_dining, size: 18),
                  ),
                if (intent['budget_range'] != null)
                  Chip(
                    label: Text('预算: ${_getBudgetText(intent['budget_range'])}'),
                    avatar: const Icon(Icons.attach_money, size: 18),
                  ),
              ],
            ),
          ],
        ),
      ),
    );
  }

  String _getTasteText(String taste) {
    switch (taste) {
      case 'light':
        return '清淡';
      case 'heavy':
        return '重口味';
      default:
        return '普通';
    }
  }

  String _getBudgetText(String budget) {
    switch (budget) {
      case 'low':
        return '经济实惠';
      case 'medium':
        return '中等消费';
      case 'high':
        return '高端消费';
      default:
        return budget;
    }
  }

  Widget _buildRestaurantCard(Map<String, dynamic> restaurant) {
    final name = restaurant['name'] as String;
    final address = restaurant['address'] as String?;
    final distance = restaurant['distance'] as int;
    final rating = restaurant['rating'] as String?;
    final cost = restaurant['cost'] as String?;
    final tel = restaurant['tel'] as String?;
    final reason = restaurant['recommendation_reason'] as String?;

    return Card(
      margin: const EdgeInsets.only(bottom: 12),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(
                    name,
                    style: const TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
                  ),
                ),
                if (rating != null)
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                    decoration: BoxDecoration(
                      color: Colors.orange,
                      borderRadius: BorderRadius.circular(12),
                    ),
                    child: Row(
                      children: [
                        const Icon(Icons.star, size: 14, color: Colors.white),
                        const SizedBox(width: 4),
                        Text(rating, style: const TextStyle(color: Colors.white)),
                      ],
                    ),
                  ),
              ],
            ),
            const SizedBox(height: 8),
            if (address != null)
              Row(
                children: [
                  const Icon(Icons.location_on, size: 16, color: Colors.grey),
                  const SizedBox(width: 4),
                  Expanded(child: Text(address, style: const TextStyle(fontSize: 14))),
                ],
              ),
            const SizedBox(height: 4),
            Row(
              children: [
                const Icon(Icons.directions_walk, size: 16, color: Colors.grey),
                const SizedBox(width: 4),
                Text('距离 ${distance}米', style: const TextStyle(fontSize: 14)),
                if (cost != null) ...[
                  const SizedBox(width: 16),
                  const Icon(Icons.attach_money, size: 16, color: Colors.grey),
                  const SizedBox(width: 4),
                  Text('人均 $cost元', style: const TextStyle(fontSize: 14)),
                ],
              ],
            ),
            if (reason != null) ...[
              const SizedBox(height: 8),
              Container(
                padding: const EdgeInsets.all(8),
                decoration: BoxDecoration(
                  color: Colors.orange.shade50,
                  borderRadius: BorderRadius.circular(8),
                ),
                child: Text(reason, style: const TextStyle(fontSize: 13)),
              ),
            ],
            if (tel != null) ...[
              const SizedBox(height: 8),
              Row(
                children: [
                  const Icon(Icons.phone, size: 16, color: Colors.grey),
                  const SizedBox(width: 4),
                  Text(tel, style: const TextStyle(fontSize: 14)),
                ],
              ),
            ],
          ],
        ),
      ),
    );
  }
}
