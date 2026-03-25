import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../../providers/ui_settings_provider.dart';
import '../../services/api_service.dart';

/// 酒店推荐界面
class HotelScreen extends StatefulWidget {
  final String destination;
  final List<dynamic> itinerary;
  
  const HotelScreen({
    super.key, 
    required this.destination,
    required this.itinerary,
  });

  @override
  State<HotelScreen> createState() => _HotelScreenState();
}

class _HotelScreenState extends State<HotelScreen> {
  bool _isLoading = false;
  Map<String, dynamic>? _result;

  @override
  void initState() {
    super.initState();
    // 自动加载推荐
    _loadRecommendations();
  }

  Future<void> _loadRecommendations() async {
    if (!mounted) return;
    setState(() {
      _isLoading = true;
    });

    try {
      final apiService = ApiService();
      final result = await apiService.recommendHotels(
        destination: widget.destination,
        itinerary: widget.itinerary,
      );

      if (result != null && result['success'] == true) {
        if (!mounted) return;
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
        title: const Text('酒店推荐'),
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
                  const Icon(Icons.hotel, size: 48, color: Color(0xFF0F2B44)),
                  const SizedBox(height: 12),
                  const Text(
                    '智能酒店推荐',
                    style: TextStyle(fontSize: 20, fontWeight: FontWeight.bold),
                  ),
                  const SizedBox(height: 8),
                  Text(
                    '基于您的旅游规划，为您推荐最合适的住宿',
                    style: const TextStyle(color: Color(0xFF1F4666)),
                    textAlign: TextAlign.center,
                  ),
                ],
              ),
            ),
            const SizedBox(height: 20),

            // 加载中或结果展示
            if (_isLoading)
              const Center(
                child: Padding(
                  padding: EdgeInsets.all(40),
                  child: CircularProgressIndicator(),
                ),
              )
            else if (_result != null)
              _buildResults(),
          ],
        ),
      ),
    );
  }

  Widget _buildResults() {
    final hotels = _result!['hotels'] as List? ?? [];
    final summary = _result!['recommendation_summary'] as String?;
    final centerName = _result!['center_name'] as String?;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        // 推荐摘要
        if (summary != null)
          Card(
            color: const Color(0xFFEAF4FB).withValues(alpha: 0.72),
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      const Icon(Icons.info, color: Colors.purple),
                      const SizedBox(width: 8),
                      if (centerName != null)
                        Expanded(
                          child: Text(
                            '推荐区域: $centerName',
                            style: const TextStyle(fontWeight: FontWeight.bold),
                          ),
                        ),
                    ],
                  ),
                  const SizedBox(height: 8),
                  Text(summary),
                ],
              ),
            ),
          ),
        const SizedBox(height: 16),

        // 酒店列表
        Text(
          '为您推荐 ${hotels.length} 家酒店',
          style: const TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
        ),
        const SizedBox(height: 12),
        ...hotels.map((h) => _buildHotelCard(h as Map<String, dynamic>)),
      ],
    );
  }

  Widget _buildHotelCard(Map<String, dynamic> hotel) {
    final name = hotel['name'] as String;
    final address = hotel['address'] as String?;
    final distance = hotel['distance'] as int;
    final rating = hotel['rating'] as String?;
    final cost = hotel['cost'] as String?;
    final tel = hotel['tel'] as String?;
    final businessArea = hotel['business_area'] as String?;
    final hotelType = hotel['hotel_type'] as String?;
    final starLabel = hotel['star_label'] as String?;
    final reason = hotel['recommendation_reason'] as String?;

    return Card(
      margin: const EdgeInsets.only(bottom: 12),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Container(
                  width: 60,
                  height: 60,
                  decoration: BoxDecoration(
                    color: Colors.purple.shade100,
                    borderRadius: BorderRadius.circular(12),
                  ),
                  child: Icon(Icons.hotel, size: 32, color: Colors.purple.shade700),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        name,
                        style: const TextStyle(fontSize: 16, fontWeight: FontWeight.bold),
                      ),
                      if (businessArea != null)
                        Text(
                          businessArea,
                          style: TextStyle(fontSize: 12, color: Colors.grey.shade600),
                        ),
                      if ((starLabel ?? '').isNotEmpty || (hotelType ?? '').isNotEmpty)
                        Padding(
                          padding: const EdgeInsets.only(top: 4),
                          child: Text(
                            [starLabel, hotelType]
                                .where((e) => (e ?? '').isNotEmpty)
                                .join(' · '),
                            style: TextStyle(fontSize: 12, color: Colors.grey.shade700),
                          ),
                        ),
                    ],
                  ),
                ),
                if (rating != null)
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                    decoration: BoxDecoration(
                      color: Colors.purple,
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
            const SizedBox(height: 12),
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
                Text('距核心区 ${(distance / 1000).toStringAsFixed(1)}公里', 
                     style: const TextStyle(fontSize: 14)),
                if (cost != null) ...[
                  const SizedBox(width: 16),
                  const Icon(Icons.attach_money, size: 16, color: Colors.grey),
                  const SizedBox(width: 4),
                  Text('参考价 $cost元/晚', style: const TextStyle(fontSize: 14)),
                ],
              ],
            ),
            if (reason != null) ...[
              const SizedBox(height: 8),
              Container(
                padding: const EdgeInsets.all(8),
                decoration: BoxDecoration(
                  color: Colors.purple.shade50,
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
