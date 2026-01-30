import 'package:flutter/material.dart';
import '../../l10n/app_localizations.dart';
import '../../services/api_service.dart';

/// 健康档案设置页面
class HealthProfileScreen extends StatefulWidget {
  const HealthProfileScreen({super.key, this.extra});

  /// 语音助手跳转时传入的今日卡路里等数据，可选展示。
  final Object? extra;

  @override
  State<HealthProfileScreen> createState() => _HealthProfileScreenState();
}

class _HealthProfileScreenState extends State<HealthProfileScreen> {
  final _formKey = GlobalKey<FormState>();
  final _heightController = TextEditingController();
  final _weightController = TextEditingController();
  final _targetCaloriesController = TextEditingController();
  
  String _gender = 'male';
  String _activityLevel = 'moderate';
  DateTime? _birthDate;
  
  bool _isLoading = true;
  bool _isSaving = false;
  
  Map<String, dynamic>? _profileData;
  
  @override
  void initState() {
    super.initState();
    _loadProfile();
  }
  
  @override
  void dispose() {
    _heightController.dispose();
    _weightController.dispose();
    _targetCaloriesController.dispose();
    super.dispose();
  }
  
  Future<void> _loadProfile() async {
    setState(() {
      _isLoading = true;
    });
    
    try {
      final apiService = ApiService();
      final profile = await apiService.getHealthProfile();
      
      if (profile != null && mounted) {
        setState(() {
          _profileData = profile;
          
          if (profile['height_cm'] != null) {
            _heightController.text = profile['height_cm'].toString();
          }
          if (profile['weight_kg'] != null) {
            _weightController.text = profile['weight_kg'].toString();
          }
          if (profile['target_calories'] != null) {
            _targetCaloriesController.text = profile['target_calories'].toString();
          }
          if (profile['gender'] != null) {
            _gender = profile['gender'];
          }
          if (profile['activity_level'] != null) {
            _activityLevel = profile['activity_level'];
          }
          if (profile['birth_date'] != null) {
            try {
              _birthDate = DateTime.parse(profile['birth_date']);
            } catch (e) {
              _birthDate = null;
            }
          }
        });
      }
    } catch (e) {
      if (mounted) {
        final l10n = AppLocalizations.of(context)!;
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(l10n.loadFailed(e.toString()))),
        );
      }
    } finally {
      setState(() {
        _isLoading = false;
      });
    }
  }
  
  Future<void> _saveProfile() async {
    if (!_formKey.currentState!.validate()) {
      return;
    }
    
    setState(() {
      _isSaving = true;
    });
    
    try {
      final apiService = ApiService();
      
      final result = await apiService.updateHealthProfile(
        heightCm: int.tryParse(_heightController.text),
        weightKg: int.tryParse(_weightController.text),
        gender: _gender,
        birthDate: _birthDate?.toIso8601String().split('T')[0],
        activityLevel: _activityLevel,
        targetCalories: int.tryParse(_targetCaloriesController.text),
      );
      
      if (result != null && mounted) {
        final l10n = AppLocalizations.of(context)!;
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(l10n.saveSuccess)),
        );
        
        // 重新加载数据
        await _loadProfile();
      }
    } catch (e) {
      if (mounted) {
        final l10n = AppLocalizations.of(context)!;
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(l10n.saveFailed(e.toString()))),
        );
      }
    } finally {
      setState(() {
        _isSaving = false;
      });
    }
  }
  
  Future<void> _selectBirthDate() async {
    final picked = await showDatePicker(
      context: context,
      initialDate: _birthDate ?? DateTime(1990, 1, 1),
      firstDate: DateTime(1900),
      lastDate: DateTime.now(),
    );
    
    if (picked != null) {
      setState(() {
        _birthDate = picked;
      });
    }
  }
  
  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    if (_isLoading) {
      return Scaffold(
        appBar: AppBar(title: Text(l10n.healthProfile)),
        body: const Center(child: CircularProgressIndicator()),
      );
    }
    
    return Scaffold(
      appBar: AppBar(
        title: Text(l10n.healthProfile),
        actions: [
          IconButton(
            icon: const Icon(Icons.save),
            onPressed: _isSaving ? null : _saveProfile,
          ),
        ],
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(16),
        child: Form(
          key: _formKey,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              // 当前健康指标展示
              if (_profileData != null && _profileData!['bmr'] != null) ...[
                Card(
                  color: Colors.blue.shade50,
                  child: Padding(
                    padding: const EdgeInsets.all(16),
                    child: Column(
                      children: [
                        const Icon(Icons.favorite, size: 48, color: Colors.red),
                        const SizedBox(height: 8),
                        Text(
                          'BMI: ${_profileData!['bmi']?.toStringAsFixed(1) ?? 'N/A'}',
                          style: const TextStyle(
                            fontSize: 24,
                            fontWeight: FontWeight.bold,
                          ),
                        ),
                        Text(
                          l10n.bmrPerDay(_profileData!['bmr']),
                          style: TextStyle(color: Colors.grey.shade700),
                        ),
                        Text(
                          l10n.tdeePerDay(_profileData!['tdee']),
                          style: TextStyle(color: Colors.grey.shade700),
                        ),
                      ],
                    ),
                  ),
                ),
                const SizedBox(height: 24),
              ],
              
              // 基本信息
              Text(
                l10n.healthBasicInfo,
                style: const TextStyle(
                  fontSize: 18,
                  fontWeight: FontWeight.bold,
                ),
              ),
              const SizedBox(height: 12),
              
              TextFormField(
                controller: _heightController,
                keyboardType: TextInputType.number,
                decoration: InputDecoration(
                  labelText: l10n.heightCm,
                  prefixIcon: const Icon(Icons.height),
                  border: const OutlineInputBorder(),
                ),
                validator: (value) {
                  if (value == null || value.isEmpty) return null;
                  final height = int.tryParse(value);
                  if (height == null || height < 50 || height > 300) {
                    return l10n.invalidHeight;
                  }
                  return null;
                },
              ),
              const SizedBox(height: 12),
              
              TextFormField(
                controller: _weightController,
                keyboardType: TextInputType.number,
                decoration: InputDecoration(
                  labelText: l10n.weightKg,
                  prefixIcon: const Icon(Icons.monitor_weight),
                  border: const OutlineInputBorder(),
                ),
                validator: (value) {
                  if (value == null || value.isEmpty) return null;
                  final weight = int.tryParse(value);
                  if (weight == null || weight < 20 || weight > 500) {
                    return l10n.invalidWeight;
                  }
                  return null;
                },
              ),
              const SizedBox(height: 12),
              
              DropdownButtonFormField<String>(
                value: _gender,
                decoration: InputDecoration(
                  labelText: l10n.gender,
                  prefixIcon: const Icon(Icons.person),
                  border: const OutlineInputBorder(),
                ),
                items: [
                  DropdownMenuItem(value: 'male', child: Text(l10n.male)),
                  DropdownMenuItem(value: 'female', child: Text(l10n.female)),
                ],
                onChanged: (value) {
                  setState(() {
                    _gender = value!;
                  });
                },
              ),
              const SizedBox(height: 12),
              
              InkWell(
                onTap: _selectBirthDate,
                child: InputDecorator(
                  decoration: InputDecoration(
                    labelText: l10n.birthDate,
                    prefixIcon: const Icon(Icons.cake),
                    border: const OutlineInputBorder(),
                  ),
                  child: Text(
                    _birthDate != null
                        ? '${_birthDate!.year}-${_birthDate!.month.toString().padLeft(2, '0')}-${_birthDate!.day.toString().padLeft(2, '0')}'
                        : l10n.pleaseSelect,
                  ),
                ),
              ),
              const SizedBox(height: 24),
              
              // 活动水平
              Text(
                l10n.activityLevel,
                style: const TextStyle(
                  fontSize: 18,
                  fontWeight: FontWeight.bold,
                ),
              ),
              const SizedBox(height: 12),
              
              DropdownButtonFormField<String>(
                value: _activityLevel,
                decoration: InputDecoration(
                  labelText: l10n.activityIntensity,
                  prefixIcon: const Icon(Icons.directions_run),
                  border: const OutlineInputBorder(),
                ),
                items: [
                  DropdownMenuItem(
                    value: 'sedentary',
                    child: Text(l10n.activitySedentary, style: const TextStyle(fontWeight: FontWeight.bold)),
                  ),
                  DropdownMenuItem(
                    value: 'light',
                    child: Text(l10n.activityLight, style: const TextStyle(fontWeight: FontWeight.bold)),
                  ),
                  DropdownMenuItem(
                    value: 'moderate',
                    child: Text(l10n.activityModerate, style: const TextStyle(fontWeight: FontWeight.bold)),
                  ),
                  DropdownMenuItem(
                    value: 'active',
                    child: Text(l10n.activityActive, style: const TextStyle(fontWeight: FontWeight.bold)),
                  ),
                  DropdownMenuItem(
                    value: 'very_active',
                    child: Text(l10n.activityVeryActive, style: const TextStyle(fontWeight: FontWeight.bold)),
                  ),
                ],
                onChanged: (value) {
                  setState(() {
                    _activityLevel = value!;
                  });
                },
              ),
              const SizedBox(height: 24),
              
              // 目标设置
              Text(
                l10n.targetSettingsOptional,
                style: const TextStyle(
                  fontSize: 18,
                  fontWeight: FontWeight.bold,
                ),
              ),
              const SizedBox(height: 12),
              
              TextFormField(
                controller: _targetCaloriesController,
                keyboardType: TextInputType.number,
                decoration: InputDecoration(
                  labelText: l10n.targetDailyCalories,
                  prefixIcon: const Icon(Icons.track_changes),
                  border: const OutlineInputBorder(),
                  helperText: l10n.targetCaloriesHelper,
                ),
                validator: (value) {
                  if (value == null || value.isEmpty) return null;
                  final calories = int.tryParse(value);
                  if (calories == null || calories < 800 || calories > 5000) {
                    return l10n.invalidCalories;
                  }
                  return null;
                },
              ),
              const SizedBox(height: 24),
              
              // 保存按钮
              SizedBox(
                height: 56,
                child: ElevatedButton.icon(
                  onPressed: _isSaving ? null : _saveProfile,
                  icon: _isSaving
                      ? const SizedBox(
                          height: 24,
                          width: 24,
                          child: CircularProgressIndicator(
                            strokeWidth: 2.5,
                            valueColor: AlwaysStoppedAnimation<Color>(Colors.white),
                          ),
                        )
                      : const Icon(Icons.save),
                  label: Text(
                    _isSaving ? l10n.saving : l10n.saveHealthProfile,
                    style: const TextStyle(fontSize: 16, fontWeight: FontWeight.bold),
                  ),
                  style: ElevatedButton.styleFrom(
                    backgroundColor: Colors.blue,
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(12),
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
}
