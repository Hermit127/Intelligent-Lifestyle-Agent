import 'package:flutter/material.dart';
import 'package:share_plus/share_plus.dart';
import '../../l10n/app_localizations.dart';
import '../../services/api_service.dart';
import '../../widgets/liquid_glass.dart';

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
      debugPrint('🌐 正在获取 ID 为 ${widget.planId} 的详情...');
      final response = await _apiService.getTravelPlanDetail(planId: widget.planId);
    
      // 打印原始数据，方便排查
      debugPrint('📥 收到响应数据: $response');

      if (response == null) {
        throw Exception('Server returned empty data');
      }
    
      if (response['success'] != true) {
        throw Exception(response['message'] ?? 'Load failed');
      }

      setState(() {
        _planDetail = response;
        _isLoading = false;
      });
    } catch (e, stack) {
      debugPrint('❌ 详情加载或解析崩溃: $e');
      debugPrint('❌ 堆栈: $stack');
      setState(() {
        _errorMessage = e.toString();
        _isLoading = false;
      });
    }
  }

  Future<void> _shareItinerary() async {
    if (_planDetail == null) return;

    final l10n = AppLocalizations.of(context)!;
    final title = _planDetail!['title'] ?? l10n.travelPlanning;
    final destination = _planDetail!['destination'] ?? '';
    final itinerary = _normalizedItinerary();
    
    final buffer = StringBuffer();
    buffer.writeln('📍 $title');
    buffer.writeln('🗺️ ${l10n.destinationPrefix}$destination');
    buffer.writeln();
    
    for (var i = 0; i < itinerary.length; i++) {
      final day = itinerary[i];
      final dayLabel = _extractDayLabel(day, i, l10n);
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
      final l10n = AppLocalizations.of(context)!;
      if (result != null && result['success'] == true) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(l10n.markedLocallySaved)),
        );
        Navigator.of(context).pop(true);
      } else {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(l10n.markFailed)),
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
    final l10n = AppLocalizations.of(context)!;
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) {
        return AlertDialog(
          title: Text(l10n.deleteHistoryPlan),
          content: Text(l10n.deleteConfirmation),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(context).pop(false),
              child: Text(l10n.cancel),
            ),
            FilledButton(
              onPressed: () => Navigator.of(context).pop(true),
              child: Text(l10n.delete),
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
          SnackBar(content: Text(l10n.historyDeleted)),
        );
        Navigator.of(context).pop(true);
      } else {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(l10n.deleteFailed)),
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

  String _extractDayLabel(Map<String, dynamic> dayData, int index, AppLocalizations l10n) {
    final title = dayData['day_title']?.toString();
    if (title != null && title.trim().isNotEmpty) {
      return title.trim();
    }
    final dayNumber = dayData['day_number'];
    if (dayNumber != null) {
      return l10n.dayNumber(dayNumber);
    }
    final date = dayData['date']?.toString();
    if (date != null && date.isNotEmpty) {
      return l10n.dayNumberWithDate(index + 1, date);
    }
    return l10n.dayNumber(index + 1);
  }

  String _extractActivityText(Map activity) {
    final value = activity['title'] ?? 
                activity['description'] ?? 
                activity['activity'] ?? 
                activity['content'] ?? '';
    return value.toString();
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    return Scaffold(
      backgroundColor: const Color(0xFFE8ECF4),
      body: SafeArea(
        child: Column(
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(20, 10, 20, 0),
              child: SizedBox(
                height: 52,
                child: Stack(
                  alignment: Alignment.center,
                  children: [
                    Align(
                      alignment: Alignment.centerLeft,
                      child: GestureDetector(
                        onTap: () => Navigator.pop(context),
                        child: Container(
                          width: 46,
                          height: 46,
                          decoration: BoxDecoration(
                            shape: BoxShape.circle,
                            color: Colors.white.withValues(alpha: 0.85),
                            boxShadow: [
                              BoxShadow(
                                color: const Color(0xFF9BAEC8).withValues(alpha: 0.2),
                                blurRadius: 12,
                                offset: const Offset(0, 4),
                              ),
                            ],
                          ),
                          child: const Icon(Icons.chevron_left_rounded,
                              color: Color(0xFF3A4A5C), size: 26),
                        ),
                      ),
                    ),
                    Center(
                      child: Text(
                        l10n.itineraryDetail,
                        style: const TextStyle(
                          color: Color(0xFF2C3E50),
                          fontSize: 20,
                          fontWeight: FontWeight.w800,
                          letterSpacing: 0.5,
                        ),
                      ),
                    ),
                    Align(
                      alignment: Alignment.centerRight,
                      child: _planDetail != null
                          ? PopupMenuButton<String>(
                              icon: Container(
                                width: 42,
                                height: 42,
                                decoration: BoxDecoration(
                                  shape: BoxShape.circle,
                                  color: Colors.white.withValues(alpha: 0.85),
                                  boxShadow: [
                                    BoxShadow(
                                      color: const Color(0xFF9BAEC8).withValues(alpha: 0.2),
                                      blurRadius: 12,
                                      offset: const Offset(0, 4),
                                    ),
                                  ],
                                ),
                                child: const Icon(Icons.more_vert_rounded,
                                    color: Color(0xFF3A4A5C), size: 20),
                              ),
                              onSelected: (value) {
                                switch (value) {
                                  case 'share':
                                    _shareItinerary();
                                    break;
                                  case 'save':
                                    _markSavedLocally();
                                    break;
                                  case 'delete':
                                    _deletePlan();
                                    break;
                                }
                              },
                              itemBuilder: (ctx) => [
                                PopupMenuItem(value: 'share', child: Text(l10n.shareAction)),
                                PopupMenuItem(value: 'save', child: Text(l10n.markSave)),
                                PopupMenuItem(value: 'delete', child: Text(l10n.delete)),
                              ],
                            )
                          : const SizedBox(width: 42),
                    ),
                  ],
                ),
              ),
            ),
            Expanded(child: _buildBody(l10n)),
          ],
        ),
      ),
    );
  }

  Widget _buildBody(AppLocalizations l10n) {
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
              l10n.loadFailedSimple,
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
              child: Text(l10n.retry),
            ),
          ],
        ),
      );
    }

    if (_planDetail == null) {
      return Center(child: Text(l10n.noData));
    }

    return SingleChildScrollView(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          _buildHeaderSection(l10n),
          const SizedBox(height: 16),
          _buildItinerarySection(l10n),
          if (_planDetail!['tips'] != null) ...[
            const SizedBox(height: 16),
            _buildTipsSection(l10n),
          ],
          const SizedBox(height: 80),
        ],
      ),
    );
  }

  Widget _glassCard({
    required Widget child,
    EdgeInsetsGeometry? padding,
    EdgeInsetsGeometry? margin,
    double radius = 24.0,
  }) {
    return LiquidGlassCard(
      borderRadius: radius,
      padding: padding ?? const EdgeInsets.all(20),
      margin: margin,
      width: double.infinity,
      child: child,
    );
  }

  Widget _buildHeaderSection(AppLocalizations l10n) {
    final destination = _planDetail?['destination']?.toString() ?? l10n.unknownDestination;
    final weatherSummary = _planDetail?['weather_summary']?.toString();
    final routeInfo = _planDetail?['route_info']?.toString();
    final estimatedCost = _planDetail?['estimated_cost']?.toString();
    final planType = _planDetail?['plan_type']?.toString();
    final explanation = _planDetail?['explanation']?.toString();

    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 20),
      child: _glassCard(
        padding: const EdgeInsets.all(22),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        destination,
                        style: const TextStyle(
                          fontSize: 22,
                          fontWeight: FontWeight.w800,
                          color: Color(0xFF1C1C1E),
                        ),
                      ),
                      const SizedBox(height: 10),
                      Row(
                        children: [
                          if (planType != null && planType.isNotEmpty)
                            Container(
                              padding: const EdgeInsets.symmetric(
                                  horizontal: 12, vertical: 5),
                              decoration: BoxDecoration(
                                color: const Color(0xFF007AFF),
                                borderRadius: BorderRadius.circular(6),
                              ),
                              child: Text(
                                planType,
                                style: const TextStyle(
                                  fontSize: 12,
                                  fontWeight: FontWeight.w600,
                                  color: Colors.white,
                                ),
                              ),
                            ),
                          if (weatherSummary != null &&
                              weatherSummary.isNotEmpty) ...[
                            const SizedBox(width: 10),
                            const Icon(Icons.wb_sunny_rounded,
                                size: 16, color: Color(0xFFE8A317)),
                            const SizedBox(width: 4),
                            Expanded(
                              child: Text(
                                weatherSummary,
                                style: const TextStyle(
                                  fontSize: 13,
                                  color: Color(0xFFE8A317),
                                  fontWeight: FontWeight.w500,
                                ),
                              ),
                            ),
                          ],
                        ],
                      ),
                    ],
                  ),
                ),
                const SizedBox(width: 12),
                Container(
                  width: 48,
                  height: 48,
                  decoration: BoxDecoration(
                    color: const Color(0xFFF0F4FF),
                    borderRadius: BorderRadius.circular(14),
                  ),
                  child: const Icon(Icons.calendar_month_rounded,
                      color: Color(0xFF007AFF), size: 24),
                ),
              ],
            ),
            if (explanation != null && explanation.isNotEmpty) ...[
              const SizedBox(height: 14),
              Text(
                explanation,
                style: const TextStyle(
                  fontSize: 14,
                  color: Color(0xFF6B7C93),
                  height: 1.5,
                ),
              ),
            ],
            if (routeInfo != null && routeInfo.isNotEmpty) ...[
              const SizedBox(height: 10),
              _buildHeaderInfoRow(
                  Icons.directions_car_rounded, routeInfo),
            ],
            if (estimatedCost != null && estimatedCost.isNotEmpty) ...[
              const SizedBox(height: 6),
              _buildHeaderInfoRow(
                  Icons.account_balance_wallet_rounded, estimatedCost),
            ],
          ],
        ),
      ),
    );
  }

  Widget _buildHeaderInfoRow(IconData icon, String text) {
    return Row(
      children: [
        Icon(icon, size: 16, color: const Color(0xFF8E99A8)),
        const SizedBox(width: 6),
        Expanded(
          child: Text(text,
              style: const TextStyle(fontSize: 13, color: Color(0xFF6B7C93))),
        ),
      ],
    );
  }

  Widget _buildItinerarySection(AppLocalizations l10n) {
    final itinerary = _normalizedItinerary();

    if (itinerary.isEmpty) {
      return Padding(
        padding: const EdgeInsets.all(16),
        child: Text(l10n.noItineraryInfo),
      );
    }

    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Container(
                width: 4.5,
                height: 22,
                decoration: BoxDecoration(
                  color: const Color(0xFF007AFF),
                  borderRadius: BorderRadius.circular(2.5),
                ),
              ),
              const SizedBox(width: 10),
              Text(
                l10n.itinerarySchedule,
                style: const TextStyle(
                  fontSize: 17,
                  fontWeight: FontWeight.w700,
                  color: Color(0xFF1C1C1E),
                ),
              ),
            ],
          ),
          const SizedBox(height: 16),
          ...itinerary.asMap().entries.map((entry) {
            final dayData = entry.value;
            return _buildDayItinerary(dayData, entry.key, l10n);
          }),
        ],
      ),
    );
  }

  Widget _buildDayItinerary(Map<String, dynamic> dayData, int index, AppLocalizations l10n) {
    final dayLabel = _extractDayLabel(dayData, index, l10n);
    final weather = dayData['weather']?.toString();
    final dayDate = dayData['date']?.toString();
    final activities = dayData['activities'] as List? ?? [];

    return Padding(
      padding: const EdgeInsets.only(bottom: 20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Container(
                width: 40,
                height: 40,
                decoration: BoxDecoration(
                  gradient: const LinearGradient(
                    colors: [Color(0xFF5B9DF5), Color(0xFF007AFF)],
                    begin: Alignment.topLeft,
                    end: Alignment.bottomRight,
                  ),
                  borderRadius: BorderRadius.circular(12),
                  boxShadow: [
                    BoxShadow(
                      color: const Color(0xFF007AFF).withValues(alpha: 0.3),
                      blurRadius: 8,
                      offset: const Offset(0, 3),
                    ),
                  ],
                ),
                child: const Icon(Icons.auto_awesome_rounded,
                    color: Colors.white, size: 20),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      dayLabel,
                      style: const TextStyle(
                        fontSize: 18,
                        fontWeight: FontWeight.w700,
                        color: Color(0xFF1C1C1E),
                      ),
                    ),
                    if ((dayDate != null && dayDate.isNotEmpty) ||
                        (weather != null && weather.isNotEmpty))
                      Padding(
                        padding: const EdgeInsets.only(top: 3),
                        child: Row(
                          children: [
                            if (dayDate != null && dayDate.isNotEmpty)
                              Text(dayDate,
                                  style: const TextStyle(
                                      fontSize: 12, color: Color(0xFF8E99A8))),
                            if (weather != null && weather.isNotEmpty) ...[
                              if (dayDate != null && dayDate.isNotEmpty)
                                const SizedBox(width: 8),
                              const Icon(Icons.wb_cloudy_outlined,
                                  size: 13, color: Color(0xFF8E99A8)),
                              const SizedBox(width: 3),
                              Text(weather,
                                  style: const TextStyle(
                                      fontSize: 12, color: Color(0xFF8E99A8))),
                            ],
                          ],
                        ),
                      ),
                  ],
                ),
              ),
            ],
          ),
          const SizedBox(height: 16),
          ...activities.asMap().entries.map((entry) {
            final activity = entry.value as Map<String, dynamic>? ?? {};
            final isLast = entry.key == activities.length - 1;
            return _buildActivityItem(activity, isLast: isLast);
          }),
        ],
      ),
    );
  }

  Widget _buildActivityItem(Map<String, dynamic> activity, {bool isLast = false}) {
    final time = activity['time']?.toString() ?? '';
    final description = _extractActivityText(activity);
    final location = activity['location']?.toString() ?? '';
    final duration = activity['duration']?.toString();
    final title = activity['title']?.toString() ?? description;

    return IntrinsicHeight(
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SizedBox(
            width: 32,
            child: Column(
              children: [
                Container(
                  width: 14,
                  height: 14,
                  decoration: BoxDecoration(
                    shape: BoxShape.circle,
                    color: Colors.white,
                    border: Border.all(
                        color: const Color(0xFF007AFF), width: 2.5),
                  ),
                ),
                if (!isLast)
                  Expanded(
                    child: Container(width: 2, color: const Color(0xFFD0DAEA)),
                  ),
              ],
            ),
          ),
          const SizedBox(width: 12),
          Expanded(
            child: _glassCard(
              margin: const EdgeInsets.only(bottom: 14),
              padding: const EdgeInsets.all(18),
              radius: 22,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      if (time.isNotEmpty)
                        Container(
                          padding: const EdgeInsets.symmetric(
                              horizontal: 14, vertical: 7),
                          decoration: BoxDecoration(
                            color: const Color(0xFF007AFF),
                            borderRadius: BorderRadius.circular(20),
                          ),
                          child: Text(
                            time,
                            style: const TextStyle(
                              fontSize: 13,
                              fontWeight: FontWeight.w700,
                              color: Colors.white,
                            ),
                          ),
                        ),
                      if (duration != null) ...[
                        const SizedBox(width: 8),
                        Container(
                          padding: const EdgeInsets.symmetric(
                              horizontal: 10, vertical: 5),
                          decoration: BoxDecoration(
                            color: const Color(0xFFFFF8E8),
                            borderRadius: BorderRadius.circular(20),
                            border: Border.all(
                                color: const Color(0xFFFFE0A0), width: 1),
                          ),
                          child: Row(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              const Icon(Icons.schedule_rounded,
                                  size: 13, color: Color(0xFFE8A317)),
                              const SizedBox(width: 4),
                              Text(
                                duration,
                                style: const TextStyle(
                                  fontSize: 12,
                                  color: Color(0xFFE8A317),
                                  fontWeight: FontWeight.w600,
                                ),
                              ),
                            ],
                          ),
                        ),
                      ],
                    ],
                  ),
                  const SizedBox(height: 12),
                  Text(
                    title,
                    style: const TextStyle(
                      fontSize: 16,
                      fontWeight: FontWeight.w700,
                      color: Color(0xFF1C1C1E),
                    ),
                  ),
                  if (title != description) ...[
                    const SizedBox(height: 6),
                    Text(
                      description,
                      style: const TextStyle(
                        fontSize: 14,
                        color: Color(0xFF6B7C93),
                        height: 1.5,
                      ),
                    ),
                  ],
                  if (location.isNotEmpty) ...[
                    const SizedBox(height: 10),
                    Row(
                      children: [
                        const Icon(Icons.location_on_outlined,
                            size: 15, color: Color(0xFFE8870E)),
                        const SizedBox(width: 4),
                        Expanded(
                          child: Text(
                            location,
                            style: const TextStyle(
                              fontSize: 13,
                              color: Color(0xFFE8870E),
                              fontWeight: FontWeight.w500,
                            ),
                          ),
                        ),
                      ],
                    ),
                  ],
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildTipsSection(AppLocalizations l10n) {
    final tips = _planDetail!['tips'] as List? ?? [];

    if (tips.isEmpty) return const SizedBox.shrink();

    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Container(
                width: 4.5,
                height: 22,
                decoration: BoxDecoration(
                  color: const Color(0xFFFF9500),
                  borderRadius: BorderRadius.circular(2.5),
                ),
              ),
              const SizedBox(width: 10),
              const Icon(Icons.tips_and_updates_rounded,
                  size: 20, color: Color(0xFFFF9500)),
              const SizedBox(width: 6),
              Text(
                l10n.warmTips,
                style: const TextStyle(
                  fontSize: 17,
                  fontWeight: FontWeight.w700,
                  color: Color(0xFF1C1C1E),
                ),
              ),
            ],
          ),
          const SizedBox(height: 14),
          _glassCard(
            padding: const EdgeInsets.all(18),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: tips.asMap().entries.map((entry) {
                return Padding(
                  padding: const EdgeInsets.only(bottom: 6),
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Text('•  ',
                          style: TextStyle(
                              fontSize: 14,
                              color: Color(0xFFFF9500),
                              fontWeight: FontWeight.bold)),
                      Expanded(
                        child: Text(
                          entry.value.toString(),
                          style: const TextStyle(
                            fontSize: 14,
                            color: Color(0xFF425466),
                            height: 1.5,
                          ),
                        ),
                      ),
                    ],
                  ),
                );
              }).toList(),
            ),
          ),
        ],
      ),
    );
  }
}
