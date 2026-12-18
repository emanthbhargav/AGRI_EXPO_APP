import 'dart:async';

import 'package:supabase_flutter/supabase_flutter.dart';

import '../models/json_utils.dart';
import '../models/user_profile.dart';
import '../network/error_mapper.dart';

/// Authentication boundary. Implementations map transport errors to
/// [AppError] (or throw raw errors that the controller maps).
abstract class AuthRepository {
  /// Restores a persisted Supabase session if present; null when signed out.
  Future<UserProfile?> restoreSession();

  /// Signs in with email/password; throws [AppError] on failure.
  Future<UserProfile> signInWithPassword({
    required String email,
    required String password,
  });

  /// Signs out and clears the persisted session (cache is cleared by the
  /// auth controller after this succeeds).
  Future<void> signOut();
}

/// Production implementation backed by Supabase GoTrue + `profiles`.
class SupabaseAuthRepository implements AuthRepository {
  SupabaseAuthRepository(this._client);

  final SupabaseClient _client;

  @override
  Future<UserProfile?> restoreSession() async {
    // `Supabase.initialize` kicks off session recovery asynchronously; give it
    // a short window to read the persisted session before declaring signed
    // out. No network call is made while waiting.
    Session? session = _client.auth.currentSession;
    if (session == null) {
      for (var i = 0; i < 16 && session == null; i++) {
        await Future<void>.delayed(const Duration(milliseconds: 50));
        session = _client.auth.currentSession;
      }
    }
    if (session == null) return null;
    return _profileFor(session.user);
  }

  @override
  Future<UserProfile> signInWithPassword({
    required String email,
    required String password,
  }) async {
    try {
      final response = await _client.auth.signInWithPassword(
        email: email,
        password: password,
      );
      final user = response.user;
      if (user == null) {
        throw const AppException(AppErrorCode.unauthenticated);
      }
      return await _profileFor(user);
    } catch (error) {
      throw mapError(error);
    }
  }

  @override
  Future<void> signOut() async {
    try {
      await _client.auth.signOut();
    } catch (error) {
      // Signing out locally must still work when the network is down; clear
      // the local session and only surface unexpected failures.
      try {
        await _client.auth.signOut(scope: SignOutScope.local);
      } catch (_) {
        // Ignore: the controller still clears cache and routes to sign-in.
      }
    }
  }

  Future<UserProfile> _profileFor(User user) async {
    String? fullName;
    String? locale;
    try {
      final row = await _client
          .from('profiles')
          .select('full_name, locale')
          .eq('id', user.id)
          .maybeSingle();
      if (row != null) {
        fullName = asStringOrNull(row['full_name']);
        locale = asStringOrNull(row['locale']);
      }
    } catch (_) {
      // Profile fetch is best-effort; the auth user still lets us sign in.
      fullName = asStringOrNull(user.userMetadata?['full_name']);
      locale = asStringOrNull(user.userMetadata?['locale']);
    }
    final email = user.email ?? '';
    return UserProfile(
      id: user.id,
      email: email.isNotEmpty ? email : asString(user.userMetadata?['email']),
      fullName: fullName,
      locale: locale,
    );
  }
}
