import 'package:flutter/material.dart';
import 'package:geolocator/geolocator.dart';
import 'package:provider/provider.dart';
import '../../l10n/app_localizations.dart';
import '../../providers/ui_settings_provider.dart';
import '../../services/api_service.dart';

/// 紧急服务推荐界面
class EmergencyScreen extends StatefulWidget {
  const EmergencyScreen({super.key});

  @override
  State<EmergencyScreen> createState() => _EmergencyScreenState();
}

class _EmergencyScreenState extends State<EmergencyScreen> {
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
        if (!mounted) return;
        setState(() {
          _currentPosition = position;
        });
      }
    } catch (e) {
      debugPrint('获取位置失败: $e');
    }
  }

  Future<void> _searchEmergencyServices() async {
    if (_textController.text.trim().isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(AppLocalizations.of(context)!.describeEmergencySituation)),
      );
      return;
    }

    if (_currentPosition == null) {
      await _getCurrentLocation();
      if (_currentPosition == null) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(AppLocalizations.of(context)!.cannotGetLocation)),
        );
        return;
      }
    }

    if (!mounted) return;
    setState(() {
      _isLoading = true;
    });

    try {
      final apiService = ApiService();
      final now = DateTime.now();
      final currentTime = '${now.hour.toString().padLeft(2, '0')}:${now.minute.toString().padLeft(2, '0')}';
      
      final result = await apiService.recommendEmergencyServices(
        userInput: _textController.text.trim(),
        longitude: _currentPosition!.longitude,
        latitude: _currentPosition!.latitude,
        currentTime: currentTime,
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
          SnackBar(content: Text(AppLocalizations.of(context)!.recommendFailed(e.toString()))),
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
    final l10n = AppLocalizations.of(context)!;
    final cardOpacity = context.watch<UiSettingsProvider>().cardOpacity;
    return Scaffold(
      appBar: AppBar(
        title: Text(l10n.emergencyServices),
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
                  const Icon(Icons.emergency, size: 48, color: Color(0xFF0F2B44)),
                  const SizedBox(height: 12),
                  Text(
                    l10n.emergencyRecommendation,
                    style: const TextStyle(fontSize: 20, fontWeight: FontWeight.bold),
                  ),
                  const SizedBox(height: 8),
                  Text(
                    l10n.emergencyDesc,
                    style: const TextStyle(color: Color(0xFF1F4666)),
                    textAlign: TextAlign.center,
                  ),
                ],
              ),
            ),
            const SizedBox(height: 20),

            // 快捷按钮
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                _buildQuickButton(l10n.imSick, Icons.medical_services, () {
                  _textController.text = l10n.imSick;
                  _searchEmergencyServices();
                }),
                _buildQuickButton(l10n.phoneLowBattery, Icons.battery_alert, () {
                  _textController.text = l10n.phoneLowBattery;
                  _searchEmergencyServices();
                }),
                _buildQuickButton(l10n.carNoGas, Icons.local_gas_station, () {
                  _textController.text = l10n.carNoGas;
                  _searchEmergencyServices();
                }),
                _buildQuickButton(l10n.buyMedicine, Icons.medication, () {
                  _textController.text = l10n.buyMedicine;
                  _searchEmergencyServices();
                }),
              ],
            ),
            const SizedBox(height: 16),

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
                          '${l10n.currentLocation}: ${_currentPosition!.latitude.toStringAsFixed(4)}, ${_currentPosition!.longitude.toStringAsFixed(4)}',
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
              decoration: InputDecoration(
                labelText: l10n.describeYourSituation,
                hintText: l10n.emergencySituationHint,
                border: const OutlineInputBorder(),
              ),
            ),
            const SizedBox(height: 16),

            // 搜索按钮
            ElevatedButton.icon(
              onPressed: _isLoading ? null : _searchEmergencyServices,
              icon: _isLoading
                  ? const SizedBox(
                      width: 20,
                      height: 20,
                      child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                    )
                  : const Icon(Icons.search),
              label: Text(_isLoading ? l10n.searching : l10n.findServices),
              style: ElevatedButton.styleFrom(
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

  Widget _buildQuickButton(String label, IconData icon, VoidCallback onTap) {
    return InkWell(
      onTap: onTap,
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
        decoration: BoxDecoration(
          color: const Color(0xFFEAF4FB).withValues(alpha: 0.72),
          borderRadius: BorderRadius.circular(20),
          border: Border.all(color: Colors.white.withValues(alpha: 0.5)),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(icon, size: 18, color: const Color(0xFF1F4666)),
            const SizedBox(width: 8),
            Text(label, style: const TextStyle(color: Color(0xFF1F4666))),
          ],
        ),
      ),
    );
  }

  Widget _buildResults() {
    final services = _result!['services'] as List? ?? [];
    final scenario = _result!['scenario'] as Map<String, dynamic>?;
    final tips = _result!['emergency_tips'] as List? ?? [];

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        // 场景识别
        if (scenario != null) _buildScenarioCard(scenario),

        // 紧急提示
        if (tips.isNotEmpty) _buildTipsCard(tips),

        // 服务点列表
        Text(
          '找到 ${services.length} 个服务点',
          style: const TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
        ),
        const SizedBox(height: 12),
        ...services.map((s) => _buildServiceCard(s as Map<String, dynamic>)),
      ],
    );
  }

  Widget _buildScenarioCard(Map<String, dynamic> scenario) {
    final description = scenario['description'] as String?;
    final severity = scenario['severity'] as String?;
    
    Color severityColor = Colors.orange;
    Color backgroundColor = Colors.orange.shade50;
    if (severity == 'high') {
      severityColor = Colors.red;
      backgroundColor = Colors.red.shade50;
    } else if (severity == 'low') {
      severityColor = Colors.green;
      backgroundColor = Colors.green.shade50;
    }

    return Card(
      color: backgroundColor,
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(Icons.info, color: severityColor),
                const SizedBox(width: 8),
                const Text('场景识别', style: TextStyle(fontWeight: FontWeight.bold)),
              ],
            ),
            if (description != null) ...[
              const SizedBox(height: 8),
              Text(description),
            ],
          ],
        ),
      ),
    );
  }

  Widget _buildTipsCard(List tips) {
    return Card(
      color: Colors.amber.shade50,
      margin: const EdgeInsets.only(bottom: 16),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Row(
              children: [
                Icon(Icons.warning, color: Colors.amber),
                SizedBox(width: 8),
                Text('重要提示', style: TextStyle(fontWeight: FontWeight.bold)),
              ],
            ),
            const SizedBox(height: 8),
            ...tips.map((tip) => Padding(
              padding: const EdgeInsets.only(bottom: 4),
              child: Text('• ${tip.toString()}'),
            )),
          ],
        ),
      ),
    );
  }

  Widget _buildServiceCard(Map<String, dynamic> service) {
    final name = service['name'] as String;
    final address = service['address'] as String?;
    final distance = service['distance'] as int;
    final tel = service['tel'] as String?;
    final serviceType = service['service_type'] as String?;
    final openStatus = service['open_status'] as Map<String, dynamic>?;
    final reason = service['recommendation_reason'] as String?;

    IconData icon = Icons.place;
    Color iconColor = Colors.blue;
    String typeText = '';

    switch (serviceType) {
      case 'hospital':
        icon = Icons.local_hospital;
        iconColor = Colors.red;
        typeText = '医院';
        break;
      case 'pharmacy':
        icon = Icons.medication;
        iconColor = Colors.green;
        typeText = '药店';
        break;
      case 'convenience_store':
        icon = Icons.store;
        iconColor = Colors.orange;
        typeText = '便利店';
        break;
      case 'gas_station':
        icon = Icons.local_gas_station;
        iconColor = Colors.blue;
        typeText = '加油站';
        break;
    }

    final isOpen = openStatus?['is_open'] == true;

    return Card(
      margin: const EdgeInsets.only(bottom: 12),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(icon, color: iconColor, size: 28),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        name,
                        style: const TextStyle(fontSize: 16, fontWeight: FontWeight.bold),
                      ),
                      if (typeText.isNotEmpty)
                        Text(typeText, style: TextStyle(fontSize: 12, color: Colors.grey.shade600)),
                    ],
                  ),
                ),
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                  decoration: BoxDecoration(
                    color: isOpen ? Colors.green : Colors.grey,
                    borderRadius: BorderRadius.circular(12),
                  ),
                  child: Text(
                    isOpen ? '营业中' : '可能未营业',
                    style: const TextStyle(color: Colors.white, fontSize: 12),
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
                Text('距离 ${distance}米', style: const TextStyle(fontSize: 14)),
              ],
            ),
            if (tel != null) ...[
              const SizedBox(height: 4),
              Row(
                children: [
                  const Icon(Icons.phone, size: 16, color: Colors.grey),
                  const SizedBox(width: 4),
                  Text(tel, style: const TextStyle(fontSize: 14)),
                ],
              ),
            ],
            if (reason != null) ...[
              const SizedBox(height: 8),
              Container(
                padding: const EdgeInsets.all(8),
                decoration: BoxDecoration(
                  color: iconColor.withOpacity(0.1),
                  borderRadius: BorderRadius.circular(8),
                ),
                child: Text(reason, style: const TextStyle(fontSize: 13)),
              ),
            ],
          ],
        ),
      ),
    );
  }
}
