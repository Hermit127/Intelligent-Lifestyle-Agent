import 'package:flutter/material.dart';
import 'package:share_plus/share_plus.dart';
import '../../services/api_service.dart';

class TravelHistoryDetailScreen extends StatefulWidget {
  final int planId;
  final String title;

  const TravelHistoryDetailScreen({
    super.key,
    required this.planId,
    required this.title,
  });

  @override
  State<TravelHistoryDetailScreen> createState() => _TravelHistoryDetailScreenState();
}

class _TravelHistoryDetailScreenState extends State<TravelHistoryDetailScreen> {
  final ApiService _apiService = ApiService();
  Map<String, dynamic>? _planDetail;
  bool _isLoading = true;
  String? _errorMessage;

  @override
  void initState() {
    super.initState();
    _loadPlanDetail();
  }

  Future<void> _loadPlanDetail() async {
    setState(() {
      _isLoading = true;
      _errorMessage = null;
    });

    try {
      final response = await _apiService.getTravelPlanDetail(planId: widget.planId);
      
      if (response == null) {
        throw Exception('加载失败');
      }
      
      if (response['success'] == false) {
        throw Exception(response['message'] ?? '加载失败');
      }

      setState(() {
        _planDetail = response;
        _isLoading = false;
      });
    } catch (e) {
      setState(() {
        _errorMessage = e.toString();
        _isLoading = false;
      });
    }
  }

  Future<void> _shareItinerary() async {
    if (_planDetail == null) return;

    final title = _planDetail!['title'] ?? '旅游规划';
    final destination = _planDetail!['destination'] ?? '';
    final itinerary = _planDetail!['itinerary'] as List? ?? [];
    
    final buffer = StringBuffer();
    buffer.writeln('📍 $title');
    buffer.writeln('🗺️ 目的地：$destination');
    buffer.writeln();
    
    for (var i = 0; i < itinerary.length; i++) {
      final day = itinerary[i] as Map<String, dynamic>? ?? {};
      final dayNumber = day['day_number'] ?? (i + 1);
      final activities = day['activities'] as List? ?? [];
      
      buffer.writeln('第$dayNumber天');
      for (var activity in activities) {
        if (activity is Map) {
          final time = activity['time'] ?? '';
          final description = activity['description'] ?? activity['activity'] ?? '';
          buffer.writeln('  $time $description');
        }
      }
      buffer.writeln();
    }
    
    await Share.share(buffer.toString(), subject: title);
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: Text(widget.title),
        actions: [
          if (_planDetail != null)
            IconButton(
              icon: const Icon(Icons.share),
              onPressed: _shareItinerary,
            ),
        ],
      ),
      body: _buildBody(),
    );
  }

  Widget _buildBody() {
    if (_isLoading) {
      return const Center(child: CircularProgressIndicator());
    }

    if (_errorMessage != null) {
      return Center(
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Icon(Icons.error_outline, size: 48, color: Colors.grey.shade400),
            const SizedBox(height: 16),
            Text(
              '加载失败',
              style: TextStyle(fontSize: 18, color: Colors.grey.shade600),
            ),
            const SizedBox(height: 8),
            Text(
              _errorMessage!,
              style: TextStyle(fontSize: 14, color: Colors.grey.shade500),
              textAlign: TextAlign.center,
            ),
            const SizedBox(height: 24),
            ElevatedButton(
              onPressed: _loadPlanDetail,
              child: const Text('重试'),
            ),
          ],
        ),
      );
    }

    if (_planDetail == null) {
      return const Center(child: Text('暂无数据'));
    }

    return SingleChildScrollView(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          _buildHeaderSection(),
          const SizedBox(height: 16),
          _buildItinerarySection(),
          if (_planDetail!['tips'] != null) ...[
            const SizedBox(height: 16),
            _buildTipsSection(),
          ],
          const SizedBox(height: 80),
        ],
      ),
    );
  }

  Widget _buildHeaderSection() {
    final destination = _planDetail!['destination'] ?? '';
    final weatherSummary = _planDetail!['weather_summary'];
    final routeInfo = _planDetail!['route_info'];
    final estimatedCost = _planDetail!['estimated_cost'];

    return Container(
      width: double.infinity,
      decoration: BoxDecoration(
        gradient: LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: [Colors.blue.shade400, Colors.blue.shade600],
        ),
      ),
      padding: const EdgeInsets.all(24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Icon(Icons.place, color: Colors.white, size: 28),
              const SizedBox(width: 8),
              Expanded(
                child: Text(
                  destination,
                  style: const TextStyle(
                    fontSize: 24,
                    fontWeight: FontWeight.bold,
                    color: Colors.white,
                  ),
                ),
              ),
            ],
          ),
          if (weatherSummary != null) ...[
            const SizedBox(height: 12),
            Row(
              children: [
                const Icon(Icons.wb_sunny, color: Colors.white70, size: 18),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(
                    weatherSummary,
                    style: const TextStyle(
                      fontSize: 14,
                      color: Colors.white70,
                    ),
                  ),
                ),
              ],
            ),
          ],
          if (routeInfo != null) ...[
            const SizedBox(height: 8),
            Row(
              children: [
                const Icon(Icons.directions_car, color: Colors.white70, size: 18),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(
                    routeInfo,
                    style: const TextStyle(
                      fontSize: 14,
                      color: Colors.white70,
                    ),
                  ),
                ),
              ],
            ),
          ],
          if (estimatedCost != null) ...[
            const SizedBox(height: 8),
            Row(
              children: [
                const Icon(Icons.account_balance_wallet, color: Colors.white70, size: 18),
                const SizedBox(width: 8),
                Text(
                  estimatedCost,
                  style: const TextStyle(
                    fontSize: 14,
                    color: Colors.white70,
                  ),
                ),
              ],
            ),
          ],
        ],
      ),
    );
  }

  Widget _buildItinerarySection() {
    final itinerary = _planDetail!['itinerary'] as List? ?? [];
    
    if (itinerary.isEmpty) {
      return const Padding(
        padding: EdgeInsets.all(16),
        child: Text('暂无行程信息'),
      );
    }

    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text(
            '行程安排',
            style: TextStyle(
              fontSize: 20,
              fontWeight: FontWeight.bold,
            ),
          ),
          const SizedBox(height: 12),
          ...itinerary.asMap().entries.map((entry) {
            final dayData = entry.value as Map<String, dynamic>? ?? {};
            return _buildDayItinerary(dayData);
          }),
        ],
      ),
    );
  }

  Widget _buildDayItinerary(Map<String, dynamic> dayData) {
    final dayNumber = dayData['day_number']?.toString() ?? '1';
    final activities = dayData['activities'] as List? ?? [];

    return Card(
      margin: const EdgeInsets.only(bottom: 12),
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(12),
      ),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
              decoration: BoxDecoration(
                color: Colors.blue.shade50,
                borderRadius: BorderRadius.circular(16),
              ),
              child: Text(
                '第$dayNumber天',
                style: TextStyle(
                  fontSize: 16,
                  fontWeight: FontWeight.bold,
                  color: Colors.blue.shade700,
                ),
              ),
            ),
            const SizedBox(height: 12),
            ...activities.asMap().entries.map((entry) {
              final activity = entry.value as Map<String, dynamic>? ?? {};
              return _buildActivityItem(activity);
            }),
          ],
        ),
      ),
    );
  }

  Widget _buildActivityItem(Map<String, dynamic> activity) {
    final time = activity['time']?.toString() ?? '';
    final description = activity['description']?.toString() ?? 
                       activity['activity']?.toString() ?? '';

    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          if (time.isNotEmpty) ...[
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
              decoration: BoxDecoration(
                color: Colors.grey.shade100,
                borderRadius: BorderRadius.circular(6),
              ),
              child: Text(
                time,
                style: TextStyle(
                  fontSize: 12,
                  color: Colors.grey.shade700,
                  fontWeight: FontWeight.w500,
                ),
              ),
            ),
            const SizedBox(width: 12),
          ],
          Expanded(
            child: Text(
              description,
              style: const TextStyle(fontSize: 14),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildTipsSection() {
    final tips = _planDetail!['tips'] as List? ?? [];
    
    if (tips.isEmpty) return const SizedBox.shrink();

    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 16),
      child: Card(
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(12),
        ),
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Icon(Icons.lightbulb, color: Colors.orange.shade400),
                  const SizedBox(width: 8),
                  const Text(
                    '温馨提示',
                    style: TextStyle(
                      fontSize: 18,
                      fontWeight: FontWeight.bold,
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 12),
              ...tips.asMap().entries.map((entry) {
                return Padding(
                  padding: const EdgeInsets.only(bottom: 8),
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        '${entry.key + 1}. ',
                        style: TextStyle(
                          fontSize: 14,
                          color: Colors.grey.shade700,
                        ),
                      ),
                      Expanded(
                        child: Text(
                          entry.value.toString(),
                          style: TextStyle(
                            fontSize: 14,
                            color: Colors.grey.shade700,
                          ),
                        ),
                      ),
                    ],
                  ),
                );
              }),
            ],
          ),
        ),
      ),
    );
  }
}
