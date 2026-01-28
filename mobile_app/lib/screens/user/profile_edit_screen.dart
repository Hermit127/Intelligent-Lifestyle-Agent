import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'package:go_router/go_router.dart';
import 'package:cached_network_image/cached_network_image.dart';
import 'package:image_picker/image_picker.dart';

import '../../core/constants/api_constants.dart';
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
  
  ImageProvider? _avatarImageProvider(dynamic profile) {
    final url = profile?.avatarUrl as String?;
    if (url == null || url.isEmpty) return null;
    return CachedNetworkImageProvider(ApiConstants.staticBaseUrl + url);
  }

  void _showAvatarOptions(
    BuildContext context,
    UserProvider userProvider,
    AppLocalizations l10n,
  ) {
    final url = userProvider.profile?.avatarUrl as String?;
    final hasAvatar = url != null && url.isNotEmpty;
    showModalBottomSheet<void>(
      context: context,
      builder: (ctx) => SafeArea(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            ListTile(
              leading: const Icon(Icons.camera_alt),
              title: Text(l10n.takePhoto),
              onTap: () async {
                await _pickAndUpload(context, ctx, userProvider, l10n, ImageSource.camera);
              },
            ),
            ListTile(
              leading: const Icon(Icons.photo_library),
              title: Text(l10n.chooseFromGallery),
              onTap: () async {
                await _pickAndUpload(context, ctx, userProvider, l10n, ImageSource.gallery);
              },
            ),
            if (hasAvatar)
              ListTile(
                leading: Icon(Icons.delete_outline, color: Colors.red.shade700),
                title: Text(l10n.removeAvatar, style: TextStyle(color: Colors.red.shade700)),
                onTap: () async {
                  await _removeAvatar(context, ctx, userProvider, l10n);
                },
              ),
            ListTile(
              leading: const Icon(Icons.close),
              title: Text(l10n.cancel),
              onTap: () => Navigator.pop(ctx),
            ),
          ],
        ),
      ),
    );
  }

  Future<void> _pickAndUpload(
    BuildContext screenContext,
    BuildContext sheetContext,
    UserProvider userProvider,
    AppLocalizations l10n,
    ImageSource source,
  ) async {
    final picker = ImagePicker();
    final x = await picker.pickImage(source: source, maxWidth: 800, imageQuality: 85);
    if (x == null) return;
    if (sheetContext.mounted) Navigator.pop(sheetContext);
    final ok = await userProvider.uploadAvatar(x);
    if (!screenContext.mounted) return;
    ScaffoldMessenger.of(screenContext).showSnackBar(
      SnackBar(
        content: Text(ok ? l10n.avatarUpdated : l10n.error),
        backgroundColor: ok ? Colors.green : Colors.red,
      ),
    );
    if (ok) setState(() {});
  }

  Future<void> _removeAvatar(
    BuildContext screenContext,
    BuildContext sheetContext,
    UserProvider userProvider,
    AppLocalizations l10n,
  ) async {
    if (sheetContext.mounted) Navigator.pop(sheetContext);
    final ok = await userProvider.deleteAvatar();
    if (!screenContext.mounted) return;
    ScaffoldMessenger.of(screenContext).showSnackBar(
      SnackBar(
        content: Text(ok ? l10n.avatarRemoved : l10n.error),
        backgroundColor: ok ? Colors.green : Colors.red,
      ),
    );
    if (ok) setState(() {});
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
              // 头像
              Center(
                child: GestureDetector(
                  onTap: () => _showAvatarOptions(context, userProvider, l10n),
                  child: Container(
                    padding: const EdgeInsets.all(4),
                    decoration: BoxDecoration(
                      shape: BoxShape.circle,
                      border: Border.all(
                        color: Theme.of(context).primaryColor.withOpacity(0.4),
                        width: 2,
                      ),
                    ),
                    child: CircleAvatar(
                      radius: 48,
                      backgroundColor: Colors.grey.shade200,
                      backgroundImage: _avatarImageProvider(userProvider.profile),
                      child: _avatarImageProvider(userProvider.profile) == null
                          ? Text(
                              userProvider.profile?.nickname?.substring(0, 1).toUpperCase() ??
                                  userProvider.profile?.username.substring(0, 1).toUpperCase() ??
                                  'U',
                              style: TextStyle(
                                fontSize: 40,
                                fontWeight: FontWeight.bold,
                                color: Colors.grey.shade600,
                              ),
                            )
                          : null,
                    ),
                  ),
                ),
              ),
              const SizedBox(height: 24),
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

