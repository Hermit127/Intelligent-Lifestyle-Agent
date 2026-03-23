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
  bool _isOperating = false;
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
    final itinerary = _normalizedItinerary();
    
    final buffer = StringBuffer();
    buffer.writeln('📍 $title');
    buffer.writeln('🗺️ 目的地：$destination');
    buffer.writeln();
    
    for (var i = 0; i < itinerary.length; i++) {
      final day = itinerary[i];
      final dayLabel = _extractDayLabel(day, i);
      final activities = day['activities'] as List? ?? [];
      
      buffer.writeln(dayLabel);
      for (var activity in activities) {
        if (activity is Map) {
          final time = activity['time'] ?? '';
          final description = _extractActivityText(activity);
          buffer.writeln('  $time $description');
        }
      }
      buffer.writeln();
    }
    
    await Share.share(buffer.toString(), subject: title);
  }

  Future<void> _markSavedLocally() async {
    if (_planDetail == null || _isOperating) return;
    setState(() {
      _isOperating = true;
    });
    try {
      final result = await _apiService.markTravelPlanSavedLocally(planId: widget.planId);
      if (!mounted) return;
      if (result != null && result['success'] == true) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('已标记为本地保存')),
        );
        Navigator.of(context).pop(true);
      } else {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('标记失败，请稍后重试')),
        );
      }
    } finally {
      if (mounted) {
        setState(() {
          _isOperating = false;
        });
      }
    }
  }

  Future<void> _deletePlan() async {
    if (_planDetail == null || _isOperating) return;
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) {
        return AlertDialog(
          title: const Text('删除历史规划'),
          content: const Text('删除后无法恢复，是否继续？'),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(context).pop(false),
              child: const Text('取消'),
            ),
            FilledButton(
              onPressed: () => Navigator.of(context).pop(true),
              child: const Text('删除'),
            ),
          ],
        );
      },
    );
    if (confirmed != true) return;

    setState(() {
      _isOperating = true;
    });
    try {
      final result = await _apiService.deleteTravelPlan(planId: widget.planId);
      if (!mounted) return;
      if (result != null && result['success'] == true) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('已删除历史规划')),
        );
        Navigator.of(context).pop(true);
      } else {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('删除失败，请稍后重试')),
        );
      }
    } finally {
      if (mounted) {
        setState(() {
          _isOperating = false;
        });
      }
    }
  }

  List<Map<String, dynamic>> _normalizedItinerary() {
    final raw = _planDetail?['itinerary'];
    if (raw is! List) return [];
    return raw
        .whereType<Map>()
        .map((item) => Map<String, dynamic>.from(item))
        .toList();
  }

  String _extractDayLabel(Map<String, dynamic> dayData, int index) {
    final title = dayData['day_title']?.toString();
    if (title != null && title.trim().isNotEmpty) {
      return title.trim();
    }
    final dayNumber = dayData['day_number'];
    if (dayNumber != null) {
      return '第$dayNumber天';
    }
    final date = dayData['date']?.toString();
    if (date != null && date.isNotEmpty) {
      return '第${index + 1}天 · $date';
    }
    return '第${index + 1}天';
  }

  String _extractActivityText(Map activity) {
    final value = activity['title'] ?? activity['description'] ?? activity['activity'] ?? '';
    return value.toString();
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
          if (_planDetail != null)
            IconButton(
              icon: _isOperating
                  ? const SizedBox(
                      width: 18,
                      height: 18,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Icon(Icons.download_done),
              onPressed: _isOperating ? null : _markSavedLocally,
              tooltip: '标记本地保存',
            ),
          if (_planDetail != null)
            IconButton(
              icon: const Icon(Icons.delete_outline),
              onPressed: _isOperating ? null : _deletePlan,
              tooltip: '删除历史规划',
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
    final itinerary = _normalizedItinerary();
    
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
            final dayData = entry.value;
            return _buildDayItinerary(dayData, entry.key);
          }),
        ],
      ),
    );
  }

  Widget _buildDayItinerary(Map<String, dynamic> dayData, int index) {
    final dayLabel = _extractDayLabel(dayData, index);
    final weather = dayData['weather']?.toString();
    final dayDate = dayData['date']?.toString();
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
                dayLabel,
                style: TextStyle(
                  fontSize: 16,
                  fontWeight: FontWeight.bold,
                  color: Colors.blue.shade700,
                ),
              ),
            ),
            if ((dayDate != null && dayDate.isNotEmpty) || (weather != null && weather.isNotEmpty)) ...[
              const SizedBox(height: 8),
              Row(
                children: [
                  if (dayDate != null && dayDate.isNotEmpty)
                    Text(
                      dayDate,
                      style: TextStyle(fontSize: 12, color: Colors.grey.shade600),
                    ),
                  if (weather != null && weather.isNotEmpty) ...[
                    if (dayDate != null && dayDate.isNotEmpty)
                      const SizedBox(width: 8),
                    Icon(Icons.wb_cloudy_outlined, size: 14, color: Colors.grey.shade600),
                    const SizedBox(width: 4),
                    Text(
                      weather,
                      style: TextStyle(fontSize: 12, color: Colors.grey.shade600),
                    ),
                  ],
                ],
              ),
            ],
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
    final description = _extractActivityText(activity);
    final location = activity['location']?.toString() ?? '';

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
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  description,
                  style: const TextStyle(fontSize: 14),
                ),
                if (location.isNotEmpty) ...[
                  const SizedBox(height: 4),
                  Text(
                    location,
                    style: TextStyle(fontSize: 12, color: Colors.grey.shade600),
                  ),
                ],
              ],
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
