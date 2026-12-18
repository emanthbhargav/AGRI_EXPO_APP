import 'package:flutter/foundation.dart';

import 'json_utils.dart';

/// Signed-in user profile (`profiles` + auth user).
@immutable
class UserProfile {
  const UserProfile({
    required this.id,
    required this.email,
    this.fullName,
    this.locale,
  });

  final String id;
  final String email;
  final String? fullName;

  /// Profile locale preference (`en`, `hi`, `te`) if known.
  final String? locale;

  String get displayName {
    final name = fullName?.trim();
    if (name != null && name.isNotEmpty) return name;
    final at = email.indexOf('@');
    return at > 0 ? email.substring(0, at) : email;
  }

  factory UserProfile.fromJson(Map<String, dynamic> json) => UserProfile(
    id: asString(json['id']),
    email: asString(json['email']),
    fullName: asStringOrNull(json['full_name']),
    locale: asStringOrNull(json['locale']),
  );

  Map<String, dynamic> toJson() => {
    'id': id,
    'email': email,
    'full_name': fullName,
    'locale': locale,
  };
}
