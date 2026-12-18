import 'package:flutter/foundation.dart';

import 'json_utils.dart';

/// Site role from `site_members.role` (doc 05 §2). UI hides controls for
/// viewers, but the server (RLS/RPC) is always the authority.
enum SiteRole {
  owner,
  operator,
  viewer,
  unknown;

  static SiteRole fromWire(String? value) {
    switch (value) {
      case 'owner':
        return SiteRole.owner;
      case 'operator':
        return SiteRole.operator;
      case 'viewer':
        return SiteRole.viewer;
      default:
        return SiteRole.unknown;
    }
  }

  String get wire => name;

  /// Owner and operator may control, acknowledge alerts and log water tests.
  bool get canOperate => this == SiteRole.owner || this == SiteRole.operator;
}

@immutable
class Site {
  const Site({
    required this.id,
    required this.orgId,
    required this.name,
    required this.timezone,
    required this.localeDefault,
    required this.livestockMode,
    required this.isDemo,
  });

  final String id;
  final String orgId;
  final String name;
  final String timezone;
  final String localeDefault;

  /// `model` or `live` (H0 is always `model`).
  final String livestockMode;
  final bool isDemo;

  bool get isModelLivestock => livestockMode != 'live';

  factory Site.fromJson(Map<String, dynamic> json) {
    return Site(
      id: asString(json['id']),
      orgId: asString(json['org_id']),
      name: asString(json['name'], fallback: 'Farm Loop'),
      timezone: asString(json['timezone'], fallback: 'Asia/Kolkata'),
      localeDefault: asString(json['locale_default'], fallback: 'en'),
      livestockMode: asString(json['livestock_mode'], fallback: 'model'),
      isDemo: asBool(json['is_demo']),
    );
  }

  Map<String, dynamic> toJson() => {
    'id': id,
    'org_id': orgId,
    'name': name,
    'timezone': timezone,
    'locale_default': localeDefault,
    'livestock_mode': livestockMode,
    'is_demo': isDemo,
  };
}

/// Site + the signed-in user's role for that site.
@immutable
class SiteContext {
  const SiteContext({required this.site, required this.role});

  final Site site;
  final SiteRole role;

  factory SiteContext.fromJson(Map<String, dynamic> json) => SiteContext(
    site: Site.fromJson(asMap(json['site'])),
    role: SiteRole.fromWire(asStringOrNull(json['role'])),
  );

  Map<String, dynamic> toJson() => {'site': site.toJson(), 'role': role.wire};
}
