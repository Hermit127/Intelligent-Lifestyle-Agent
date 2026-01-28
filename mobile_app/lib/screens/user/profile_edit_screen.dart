import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'package:go_router/go_router.dart';

import '../../providers/user_provider.dart';
import '../../l10n/app_localizations.dart';

/// 编辑档案页面
class ProfileEditScreen extends StatefulWidget {
  const ProfileEditScreen({super.key});

  @override
  State<ProfileEditScreen> createState() => _ProfileEditScreenState();
}

class _ProfileEditScreenState extends State<ProfileEditScreen> {
  final _formKey = GlobalKey<FormState>();
  late TextEditingController _nicknameController;
  
  // 使用英文作为内部值，这样不受语言切换影响
  final List<String> _allergyKeys = [
    'seafood',
    'peanuts',
    'gluten',
    'eggs',
    'dairy',
    'nuts',
    'soy',
  ];
  
  final List<String> _preferenceKeys = [
    'vegetarian',
    'lowsugar',
    'lowfat',
    'lowsalt',
    'highprotein',
    'nospicy',
  ];
  
  Set<String> _selectedAllergies = {};
  Set<String> _selectedPreferences = {};
  
  @override
  void initState() {
    super.initState();
    final profile = context.read<UserProvider>().profile;
    _nicknameController = TextEditingController(text: profile?.nickname ?? '');
    _selectedAllergies = Set.from(profile?.allergies ?? []);
    _selectedPreferences = Set.from(profile?.dietaryPreferences ?? []);
  }
  
  @override
  void dispose() {
    _nicknameController.dispose();
    super.dispose();
  }
  
  Future<void> _saveProfile() async {
    if (!_formKey.currentState!.validate()) return;
    
    final l10n = AppLocalizations.of(context)!;
    final userProvider = context.read<UserProvider>();
    final success = await userProvider.updateProfile(
      nickname: _nicknameController.text.trim().isNotEmpty 
          ? _nicknameController.text.trim() 
          : null,
      allergies: _selectedAllergies.toList(),
      dietaryPreferences: _selectedPreferences.toList(),
    );
    
    if (mounted) {
      if (success) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(l10n.saveSuccess)),
        );
        context.pop();
      } else {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(l10n.error)),
        );
      }
    }
  }
  
  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    final userProvider = context.watch<UserProvider>();
    
    return Scaffold(
      appBar: AppBar(
        title: Text(l10n.editProfile),
        actions: [
          TextButton(
            onPressed: userProvider.isLoading ? null : _saveProfile,
            child: Text(l10n.save),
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
              // 基础信息
              Row(
                children: [
                  Icon(Icons.info_outline, color: Theme.of(context).primaryColor, size: 24),
                  const SizedBox(width: 8),
                  Text(
                    l10n.basicInfo,
                    style: const TextStyle(
                      fontSize: 20,
                      fontWeight: FontWeight.bold,
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 16),
              Card(
                elevation: 2,
                child: Padding(
                  padding: const EdgeInsets.all(16),
                  child: TextFormField(
                    controller: _nicknameController,
                    decoration: InputDecoration(
                      labelText: l10n.nicknameLabel,
                      hintText: l10n.nicknameHint,
                      prefixIcon: const Icon(Icons.person_outline),
                      border: InputBorder.none,
                      filled: false,
                    ),
                    validator: (value) {
                      if (value != null && value.length > 20) {
                        return l10n.pleaseEnterNickname;
                      }
                      return null;
                    },
                  ),
                ),
              ),
              const SizedBox(height: 32),
              
              // 过敏源
              Row(
                children: [
                  Icon(Icons.warning_amber_outlined, color: Colors.red.shade700, size: 24),
                  const SizedBox(width: 8),
                  Text(
                    l10n.allergiesLabel,
                    style: const TextStyle(
                      fontSize: 20,
                      fontWeight: FontWeight.bold,
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 8),
              Text(
                l10n.allergiesDesc,
                style: TextStyle(
                  color: Colors.grey.shade600,
                  fontSize: 14,
                ),
              ),
              const SizedBox(height: 12),
              Container(
                padding: const EdgeInsets.all(16),
                decoration: BoxDecoration(
                  color: Colors.red.shade50,
                  borderRadius: BorderRadius.circular(12),
                  border: Border.all(
                    color: Colors.red.shade200!,
                    width: 1.5,
                  ),
                ),
                child: Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: _allergyKeys.map((key) {
                    final isSelected = _selectedAllergies.contains(key);
                    return FilterChip(
                      label: Text(_getAllergyLabel(l10n, key)),
                      selected: isSelected,
                      selectedColor: Colors.red.shade300,
                      checkmarkColor: Colors.white,
                      backgroundColor: Colors.white,
                      side: BorderSide(
                        color: isSelected ? Colors.red.shade300! : Colors.red.shade200!,
                        width: 1.5,
                      ),
                      onSelected: (selected) {
                        setState(() {
                          if (selected) {
                            _selectedAllergies.add(key);
                          } else {
                            _selectedAllergies.remove(key);
                          }
                        });
                      },
                    );
                  }).toList(),
                ),
              ),
              const SizedBox(height: 32),
              
              // 饮食偏好
              Row(
                children: [
                  Icon(Icons.restaurant_outlined, color: Colors.green.shade700, size: 24),
                  const SizedBox(width: 8),
                  Text(
                    l10n.preferencesLabel,
                    style: const TextStyle(
                      fontSize: 20,
                      fontWeight: FontWeight.bold,
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 8),
              Text(
                l10n.preferencesDesc,
                style: TextStyle(
                  color: Colors.grey.shade600,
                  fontSize: 14,
                ),
              ),
              const SizedBox(height: 12),
              Container(
                padding: const EdgeInsets.all(16),
                decoration: BoxDecoration(
                  color: Colors.green.shade50,
                  borderRadius: BorderRadius.circular(12),
                  border: Border.all(
                    color: Colors.green.shade200!,
                    width: 1.5,
                  ),
                ),
                child: Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: _preferenceKeys.map((key) {
                    final isSelected = _selectedPreferences.contains(key);
                    return FilterChip(
                      label: Text(_getPreferenceLabel(l10n, key)),
                      selected: isSelected,
                      selectedColor: Colors.green.shade300,
                      checkmarkColor: Colors.white,
                      backgroundColor: Colors.white,
                      side: BorderSide(
                        color: isSelected ? Colors.green.shade300! : Colors.green.shade200!,
                        width: 1.5,
                      ),
                      onSelected: (selected) {
                        setState(() {
                          if (selected) {
                            _selectedPreferences.add(key);
                          } else {
                            _selectedPreferences.remove(key);
                          }
                        });
                      },
                    );
                  }).toList(),
                ),
              ),
              const SizedBox(height: 32),
              
              // 保存按钮
              SizedBox(
                width: double.infinity,
                height: 54,
                child: ElevatedButton.icon(
                  onPressed: userProvider.isLoading ? null : _saveProfile,
                  icon: userProvider.isLoading
                      ? const SizedBox(
                          height: 24,
                          width: 24,
                          child: CircularProgressIndicator(
                            strokeWidth: 2.5,
                            valueColor: AlwaysStoppedAnimation<Color>(Colors.white),
                          ),
                        )
                      : const Icon(Icons.check_circle_outline),
                  label: Text(
                    userProvider.isLoading ? l10n.saving : l10n.saveSettings,
                    style: const TextStyle(fontSize: 16, fontWeight: FontWeight.bold),
                  ),
                  style: ElevatedButton.styleFrom(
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
  
  String _getAllergyLabel(AppLocalizations l10n, String key) {
    switch (key) {
      case 'seafood':
        return l10n.allergySeafood;
      case 'peanuts':
        return l10n.allergyPeanuts;
      case 'gluten':
        return l10n.allergyGluten;
      case 'eggs':
        return l10n.allergyEggs;
      case 'dairy':
        return l10n.allergyDairy;
      case 'nuts':
        return l10n.allergyNuts;
      case 'soy':
        return l10n.allergySoy;
      default:
        return key;
    }
  }
  
  String _getPreferenceLabel(AppLocalizations l10n, String key) {
    switch (key) {
      case 'vegetarian':
        return l10n.prefVegetarian;
      case 'lowsugar':
        return l10n.prefLowSugar;
      case 'lowfat':
        return l10n.prefLowFat;
      case 'lowsalt':
        return l10n.prefLowSalt;
      case 'highprotein':
        return l10n.prefHighProtein;
      case 'nospicy':
        return l10n.prefNoSpicy;
      default:
        return key;
    }
  }
}

