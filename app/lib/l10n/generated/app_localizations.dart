import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter/widgets.dart';
import 'package:material_ui/material_ui.dart' show GlobalMaterialLocalizations;
import 'package:intl/intl.dart' as intl;

import 'app_localizations_en.dart';
import 'app_localizations_hi.dart';
import 'app_localizations_te.dart';

// ignore_for_file: type=lint

/// Callers can lookup localized strings with an instance of AppLocalizations
/// returned by `AppLocalizations.of(context)`.
///
/// Applications need to include `AppLocalizations.delegate()` in their app's
/// `localizationDelegates` list, and the locales they support in the app's
/// `supportedLocales` list. For example:
///
/// ```dart
/// import 'generated/app_localizations.dart';
///
/// return MaterialApp(
///   localizationsDelegates: AppLocalizations.localizationsDelegates,
///   supportedLocales: AppLocalizations.supportedLocales,
///   home: MyApplicationHome(),
/// );
/// ```
///
/// ## Update pubspec.yaml
///
/// Please make sure to update your pubspec.yaml to include the following
/// packages:
///
/// ```yaml
/// dependencies:
///   # Internationalization support.
///   flutter_localizations:
///     sdk: flutter
///   intl: any # Use the pinned version from flutter_localizations
///
///   # Rest of dependencies
/// ```
///
/// ## iOS Applications
///
/// iOS applications define key application metadata, including supported
/// locales, in an Info.plist file that is built into the application bundle.
/// To configure the locales supported by your app, you’ll need to edit this
/// file.
///
/// First, open your project’s ios/Runner.xcworkspace Xcode workspace file.
/// Then, in the Project Navigator, open the Info.plist file under the Runner
/// project’s Runner folder.
///
/// Next, select the Information Property List item, select Add Item from the
/// Editor menu, then select Localizations from the pop-up menu.
///
/// Select and expand the newly-created Localizations item then, for each
/// locale your application supports, add a new item and select the locale
/// you wish to add from the pop-up menu in the Value field. This list should
/// be consistent with the languages listed in the AppLocalizations.supportedLocales
/// property.
abstract class AppLocalizations {
  AppLocalizations(String locale)
    : localeName = intl.Intl.canonicalizedLocale(locale.toString());

  final String localeName;

  static AppLocalizations of(BuildContext context) {
    return Localizations.of<AppLocalizations>(context, AppLocalizations)!;
  }

  static const LocalizationsDelegate<AppLocalizations> delegate =
      _AppLocalizationsDelegate();

  /// A list of this localizations delegate along with the default localizations
  /// delegates.
  ///
  /// Returns a list of localizations delegates containing this delegate along with
  /// GlobalMaterialLocalizations.delegates.
  ///
  /// Additional delegates can be added by appending to this list in
  /// MaterialApp. This list does not have to be used at all if a custom list
  /// of delegates is preferred or required.
  static const List<LocalizationsDelegate<dynamic>> localizationsDelegates =
      <LocalizationsDelegate<dynamic>>[
        delegate,
        ...GlobalMaterialLocalizations.delegates,
      ];

  /// A list of this localizations delegate's supported locales.
  static const List<Locale> supportedLocales = <Locale>[
    Locale('en'),
    Locale('hi'),
    Locale('te'),
  ];

  /// No description provided for @appName.
  ///
  /// In en, this message translates to:
  /// **'Farm Loop'**
  String get appName;

  /// No description provided for @tagline.
  ///
  /// In en, this message translates to:
  /// **'See your water. Grow with less.'**
  String get tagline;

  /// No description provided for @versionFooter.
  ///
  /// In en, this message translates to:
  /// **'v{version} ({build})'**
  String versionFooter({required String version, required String build});

  /// No description provided for @demoBuildFooter.
  ///
  /// In en, this message translates to:
  /// **'Demo build'**
  String get demoBuildFooter;

  /// No description provided for @languageButton.
  ///
  /// In en, this message translates to:
  /// **'English · हिन्दी · తెలుగు'**
  String get languageButton;

  /// No description provided for @languageEnglish.
  ///
  /// In en, this message translates to:
  /// **'English'**
  String get languageEnglish;

  /// No description provided for @languageHindi.
  ///
  /// In en, this message translates to:
  /// **'हिन्दी'**
  String get languageHindi;

  /// No description provided for @languageTelugu.
  ///
  /// In en, this message translates to:
  /// **'తెలుగు'**
  String get languageTelugu;

  /// No description provided for @actionRetry.
  ///
  /// In en, this message translates to:
  /// **'Retry'**
  String get actionRetry;

  /// No description provided for @actionCancel.
  ///
  /// In en, this message translates to:
  /// **'Cancel'**
  String get actionCancel;

  /// No description provided for @actionBack.
  ///
  /// In en, this message translates to:
  /// **'Back'**
  String get actionBack;

  /// No description provided for @actionClose.
  ///
  /// In en, this message translates to:
  /// **'Close'**
  String get actionClose;

  /// No description provided for @actionView.
  ///
  /// In en, this message translates to:
  /// **'View'**
  String get actionView;

  /// No description provided for @actionSeeAll.
  ///
  /// In en, this message translates to:
  /// **'See all'**
  String get actionSeeAll;

  /// No description provided for @actionSignOut.
  ///
  /// In en, this message translates to:
  /// **'Sign out'**
  String get actionSignOut;

  /// No description provided for @actionOk.
  ///
  /// In en, this message translates to:
  /// **'OK'**
  String get actionOk;

  /// No description provided for @actionRefresh.
  ///
  /// In en, this message translates to:
  /// **'Refresh'**
  String get actionRefresh;

  /// No description provided for @actionSave.
  ///
  /// In en, this message translates to:
  /// **'Save'**
  String get actionSave;

  /// No description provided for @loadingLabel.
  ///
  /// In en, this message translates to:
  /// **'Loading…'**
  String get loadingLabel;

  /// No description provided for @placeholderComingSoon.
  ///
  /// In en, this message translates to:
  /// **'Coming soon'**
  String get placeholderComingSoon;

  /// No description provided for @placeholderBody.
  ///
  /// In en, this message translates to:
  /// **'This screen will be available in the next update of this demo build.'**
  String get placeholderBody;

  /// No description provided for @navHome.
  ///
  /// In en, this message translates to:
  /// **'Home'**
  String get navHome;

  /// No description provided for @navZones.
  ///
  /// In en, this message translates to:
  /// **'Zones'**
  String get navZones;

  /// No description provided for @navWater.
  ///
  /// In en, this message translates to:
  /// **'Water'**
  String get navWater;

  /// No description provided for @navInsights.
  ///
  /// In en, this message translates to:
  /// **'Insights'**
  String get navInsights;

  /// No description provided for @navMore.
  ///
  /// In en, this message translates to:
  /// **'More'**
  String get navMore;

  /// No description provided for @chipLive.
  ///
  /// In en, this message translates to:
  /// **'Live'**
  String get chipLive;

  /// No description provided for @chipDemo.
  ///
  /// In en, this message translates to:
  /// **'Demo'**
  String get chipDemo;

  /// No description provided for @chipOffline.
  ///
  /// In en, this message translates to:
  /// **'Offline'**
  String get chipOffline;

  /// No description provided for @modeAuto.
  ///
  /// In en, this message translates to:
  /// **'Auto'**
  String get modeAuto;

  /// No description provided for @modeManual.
  ///
  /// In en, this message translates to:
  /// **'Manual'**
  String get modeManual;

  /// No description provided for @modeMaintenance.
  ///
  /// In en, this message translates to:
  /// **'Maintenance'**
  String get modeMaintenance;

  /// No description provided for @timeJustNow.
  ///
  /// In en, this message translates to:
  /// **'just now'**
  String get timeJustNow;

  /// No description provided for @timeSecondsAgo.
  ///
  /// In en, this message translates to:
  /// **'{count} s ago'**
  String timeSecondsAgo({required int count});

  /// No description provided for @timeMinutesAgo.
  ///
  /// In en, this message translates to:
  /// **'{count} min ago'**
  String timeMinutesAgo({required int count});

  /// No description provided for @timeHoursAgo.
  ///
  /// In en, this message translates to:
  /// **'{count} h ago'**
  String timeHoursAgo({required int count});

  /// No description provided for @timeDaysAgo.
  ///
  /// In en, this message translates to:
  /// **'{count} d ago'**
  String timeDaysAgo({required int count});

  /// No description provided for @timeUnknown.
  ///
  /// In en, this message translates to:
  /// **'unknown time'**
  String get timeUnknown;

  /// No description provided for @lastUpdatedLabel.
  ///
  /// In en, this message translates to:
  /// **'Last updated {age}'**
  String lastUpdatedLabel({required String age});

  /// No description provided for @sourceLabel.
  ///
  /// In en, this message translates to:
  /// **'Source: {source}'**
  String sourceLabel({required String source});

  /// No description provided for @sourceDevice.
  ///
  /// In en, this message translates to:
  /// **'Device'**
  String get sourceDevice;

  /// No description provided for @sourceSimulator.
  ///
  /// In en, this message translates to:
  /// **'Simulator (demo)'**
  String get sourceSimulator;

  /// No description provided for @sourceSeed.
  ///
  /// In en, this message translates to:
  /// **'Seeded demo data'**
  String get sourceSeed;

  /// No description provided for @sourceWorker.
  ///
  /// In en, this message translates to:
  /// **'Backend'**
  String get sourceWorker;

  /// No description provided for @sourceRpc.
  ///
  /// In en, this message translates to:
  /// **'Water test check'**
  String get sourceRpc;

  /// No description provided for @signInEmailLabel.
  ///
  /// In en, this message translates to:
  /// **'Email'**
  String get signInEmailLabel;

  /// No description provided for @signInEmailHint.
  ///
  /// In en, this message translates to:
  /// **'farmer@example.com'**
  String get signInEmailHint;

  /// No description provided for @signInPasswordLabel.
  ///
  /// In en, this message translates to:
  /// **'Password'**
  String get signInPasswordLabel;

  /// No description provided for @signInShowPassword.
  ///
  /// In en, this message translates to:
  /// **'Show password'**
  String get signInShowPassword;

  /// No description provided for @signInHidePassword.
  ///
  /// In en, this message translates to:
  /// **'Hide password'**
  String get signInHidePassword;

  /// No description provided for @signInButton.
  ///
  /// In en, this message translates to:
  /// **'Sign in'**
  String get signInButton;

  /// No description provided for @signInSigningIn.
  ///
  /// In en, this message translates to:
  /// **'Signing in…'**
  String get signInSigningIn;

  /// No description provided for @signInDemoButton.
  ///
  /// In en, this message translates to:
  /// **'Sign in as demo'**
  String get signInDemoButton;

  /// No description provided for @signInEmailRequired.
  ///
  /// In en, this message translates to:
  /// **'Enter your email address.'**
  String get signInEmailRequired;

  /// No description provided for @signInEmailInvalid.
  ///
  /// In en, this message translates to:
  /// **'Enter a valid email address.'**
  String get signInEmailInvalid;

  /// No description provided for @signInPasswordRequired.
  ///
  /// In en, this message translates to:
  /// **'Enter your password.'**
  String get signInPasswordRequired;

  /// No description provided for @signInInvalidCredentialsTitle.
  ///
  /// In en, this message translates to:
  /// **'Could not sign in'**
  String get signInInvalidCredentialsTitle;

  /// No description provided for @signInInvalidCredentialsBody.
  ///
  /// In en, this message translates to:
  /// **'Email or password is incorrect.'**
  String get signInInvalidCredentialsBody;

  /// No description provided for @signInNetworkTitle.
  ///
  /// In en, this message translates to:
  /// **'Could not reach Farm Loop'**
  String get signInNetworkTitle;

  /// No description provided for @signInNetworkBody.
  ///
  /// In en, this message translates to:
  /// **'Check your connection and try again.'**
  String get signInNetworkBody;

  /// No description provided for @signInLanguageSheetTitle.
  ///
  /// In en, this message translates to:
  /// **'Language'**
  String get signInLanguageSheetTitle;

  /// No description provided for @configErrorTitle.
  ///
  /// In en, this message translates to:
  /// **'App isn\'t configured'**
  String get configErrorTitle;

  /// No description provided for @configErrorBody.
  ///
  /// In en, this message translates to:
  /// **'This build is missing required settings: {missing}.'**
  String configErrorBody({required String missing});

  /// No description provided for @configErrorHint.
  ///
  /// In en, this message translates to:
  /// **'Rebuild with --dart-define for SUPABASE_URL, SUPABASE_ANON_KEY and SITE_ID.'**
  String get configErrorHint;

  /// No description provided for @demoRibbonSimulated.
  ///
  /// In en, this message translates to:
  /// **'Demo — simulated device'**
  String get demoRibbonSimulated;

  /// No description provided for @demoRibbonSeeded.
  ///
  /// In en, this message translates to:
  /// **'Demo — seeded data'**
  String get demoRibbonSeeded;

  /// No description provided for @offlineBanner.
  ///
  /// In en, this message translates to:
  /// **'Offline — last updated {age}'**
  String offlineBanner({required String age});

  /// No description provided for @offlineBannerNoData.
  ///
  /// In en, this message translates to:
  /// **'Offline — no saved data yet'**
  String get offlineBannerNoData;

  /// No description provided for @staleBanner.
  ///
  /// In en, this message translates to:
  /// **'Last updated {age} — readings may be out of date'**
  String staleBanner({required String age});

  /// No description provided for @offlineHelper.
  ///
  /// In en, this message translates to:
  /// **'You\'re offline. You can view the last update, but pump controls need a connection.'**
  String get offlineHelper;

  /// No description provided for @offlineNoCacheTitle.
  ///
  /// In en, this message translates to:
  /// **'No saved data yet'**
  String get offlineNoCacheTitle;

  /// No description provided for @offlineNoCacheBody.
  ///
  /// In en, this message translates to:
  /// **'Connect to the internet to load your farm for the first time.'**
  String get offlineNoCacheBody;

  /// No description provided for @refreshFailed.
  ///
  /// In en, this message translates to:
  /// **'Couldn\'t refresh. Showing the last saved data.'**
  String get refreshFailed;

  /// No description provided for @reconnecting.
  ///
  /// In en, this message translates to:
  /// **'Reconnecting…'**
  String get reconnecting;

  /// No description provided for @alertsTitle.
  ///
  /// In en, this message translates to:
  /// **'Alerts'**
  String get alertsTitle;

  /// No description provided for @alertsBellTooltip.
  ///
  /// In en, this message translates to:
  /// **'Alerts'**
  String get alertsBellTooltip;

  /// No description provided for @alertsBellSemanticsNone.
  ///
  /// In en, this message translates to:
  /// **'Alerts, none open'**
  String get alertsBellSemanticsNone;

  /// No description provided for @alertsBellSemantics.
  ///
  /// In en, this message translates to:
  /// **'Alerts, {count} open'**
  String alertsBellSemantics({required int count});

  /// No description provided for @homeLoopTitle.
  ///
  /// In en, this message translates to:
  /// **'Your farm loop'**
  String get homeLoopTitle;

  /// No description provided for @loopWaterTitle.
  ///
  /// In en, this message translates to:
  /// **'Water'**
  String get loopWaterTitle;

  /// No description provided for @loopFishTitle.
  ///
  /// In en, this message translates to:
  /// **'Fish'**
  String get loopFishTitle;

  /// No description provided for @loopWasteTitle.
  ///
  /// In en, this message translates to:
  /// **'Waste'**
  String get loopWasteTitle;

  /// No description provided for @loopWaterOk.
  ///
  /// In en, this message translates to:
  /// **'Tank OK'**
  String get loopWaterOk;

  /// No description provided for @loopWaterLow.
  ///
  /// In en, this message translates to:
  /// **'Tank low'**
  String get loopWaterLow;

  /// No description provided for @loopUnavailable.
  ///
  /// In en, this message translates to:
  /// **'Unavailable'**
  String get loopUnavailable;

  /// No description provided for @loopFishOk.
  ///
  /// In en, this message translates to:
  /// **'{temp} °C · model fish'**
  String loopFishOk({required String temp});

  /// No description provided for @loopFishTooWarm.
  ///
  /// In en, this message translates to:
  /// **'{temp} °C · too warm'**
  String loopFishTooWarm({required String temp});

  /// No description provided for @loopFishTooCool.
  ///
  /// In en, this message translates to:
  /// **'{temp} °C · too cool'**
  String loopFishTooCool({required String temp});

  /// No description provided for @loopWasteOk.
  ///
  /// In en, this message translates to:
  /// **'Composting'**
  String get loopWasteOk;

  /// No description provided for @loopStripSemantics.
  ///
  /// In en, this message translates to:
  /// **'{title}: {status}'**
  String loopStripSemantics({required String title, required String status});

  /// No description provided for @homeAlertsAllClear.
  ///
  /// In en, this message translates to:
  /// **'All clear'**
  String get homeAlertsAllClear;

  /// No description provided for @homeWarningsOne.
  ///
  /// In en, this message translates to:
  /// **'1 warning'**
  String get homeWarningsOne;

  /// No description provided for @homeWarningsCount.
  ///
  /// In en, this message translates to:
  /// **'{count} warnings'**
  String homeWarningsCount({required int count});

  /// No description provided for @homeWaterTodayTitle.
  ///
  /// In en, this message translates to:
  /// **'Water used today'**
  String get homeWaterTodayTitle;

  /// No description provided for @estimatedLabel.
  ///
  /// In en, this message translates to:
  /// **'Estimated'**
  String get estimatedLabel;

  /// No description provided for @homePumpTime.
  ///
  /// In en, this message translates to:
  /// **'Pump time'**
  String get homePumpTime;

  /// No description provided for @homeWaterNotCalibrated.
  ///
  /// In en, this message translates to:
  /// **'Not calibrated'**
  String get homeWaterNotCalibrated;

  /// No description provided for @homeWaterMethodNote.
  ///
  /// In en, this message translates to:
  /// **'Estimated water = pump run time × measured flow rate.'**
  String get homeWaterMethodNote;

  /// No description provided for @pumpTimeValue.
  ///
  /// In en, this message translates to:
  /// **'{minutes} min {seconds} s'**
  String pumpTimeValue({required int minutes, required int seconds});

  /// No description provided for @pumpTimeHoursMinutes.
  ///
  /// In en, this message translates to:
  /// **'{hours} h {minutes} min'**
  String pumpTimeHoursMinutes({required int hours, required int minutes});

  /// No description provided for @litresValue.
  ///
  /// In en, this message translates to:
  /// **'{litres} L'**
  String litresValue({required String litres});

  /// No description provided for @homeZonesTitle.
  ///
  /// In en, this message translates to:
  /// **'Zones'**
  String get homeZonesTitle;

  /// No description provided for @homeQuickActionsTitle.
  ///
  /// In en, this message translates to:
  /// **'Quick actions'**
  String get homeQuickActionsTitle;

  /// No description provided for @quickActionWaterZone.
  ///
  /// In en, this message translates to:
  /// **'Water a zone'**
  String get quickActionWaterZone;

  /// No description provided for @quickActionLogWaterTest.
  ///
  /// In en, this message translates to:
  /// **'Log water test'**
  String get quickActionLogWaterTest;

  /// No description provided for @quickActionViewTrial.
  ///
  /// In en, this message translates to:
  /// **'View trial'**
  String get quickActionViewTrial;

  /// No description provided for @homeEmptyTitle.
  ///
  /// In en, this message translates to:
  /// **'No farm data yet'**
  String get homeEmptyTitle;

  /// No description provided for @homeEmptyBody.
  ///
  /// In en, this message translates to:
  /// **'Connect to the internet and pull to refresh.'**
  String get homeEmptyBody;

  /// No description provided for @homeErrorTitle.
  ///
  /// In en, this message translates to:
  /// **'Couldn\'t load farm data'**
  String get homeErrorTitle;

  /// No description provided for @zonesTitle.
  ///
  /// In en, this message translates to:
  /// **'Zones'**
  String get zonesTitle;

  /// No description provided for @zonesHelper.
  ///
  /// In en, this message translates to:
  /// **'Soil moisture is a relative index from each probe\'s dry/wet calibration.'**
  String get zonesHelper;

  /// No description provided for @zonesPausedBanner.
  ///
  /// In en, this message translates to:
  /// **'Irrigation paused — rain tank is low.'**
  String get zonesPausedBanner;

  /// No description provided for @zoneName.
  ///
  /// In en, this message translates to:
  /// **'Zone {zone}'**
  String zoneName({required int zone});

  /// No description provided for @zoneStatusOk.
  ///
  /// In en, this message translates to:
  /// **'OK'**
  String get zoneStatusOk;

  /// No description provided for @zoneStatusDry.
  ///
  /// In en, this message translates to:
  /// **'Dry'**
  String get zoneStatusDry;

  /// No description provided for @zoneStatusWatering.
  ///
  /// In en, this message translates to:
  /// **'Watering'**
  String get zoneStatusWatering;

  /// No description provided for @zoneStatusBlocked.
  ///
  /// In en, this message translates to:
  /// **'Blocked'**
  String get zoneStatusBlocked;

  /// No description provided for @zoneStatusSensorUnavailable.
  ///
  /// In en, this message translates to:
  /// **'Sensor unavailable'**
  String get zoneStatusSensorUnavailable;

  /// No description provided for @zoneBlockedRainLow.
  ///
  /// In en, this message translates to:
  /// **'Blocked — rain tank low'**
  String get zoneBlockedRainLow;

  /// No description provided for @zoneBlockedEstop.
  ///
  /// In en, this message translates to:
  /// **'Blocked — emergency stop engaged'**
  String get zoneBlockedEstop;

  /// No description provided for @zoneBlockedExpander.
  ///
  /// In en, this message translates to:
  /// **'Blocked — control expander fault'**
  String get zoneBlockedExpander;

  /// No description provided for @zoneBlockedDailyLimit.
  ///
  /// In en, this message translates to:
  /// **'Blocked — daily limit reached'**
  String get zoneBlockedDailyLimit;

  /// No description provided for @zoneBlockedGeneric.
  ///
  /// In en, this message translates to:
  /// **'Blocked'**
  String get zoneBlockedGeneric;

  /// No description provided for @zoneMoistureLabel.
  ///
  /// In en, this message translates to:
  /// **'Soil moisture'**
  String get zoneMoistureLabel;

  /// No description provided for @zoneThresholdWaterBelow.
  ///
  /// In en, this message translates to:
  /// **'Water below {onBelow}%'**
  String zoneThresholdWaterBelow({required int onBelow});

  /// No description provided for @zoneThresholdStopAt.
  ///
  /// In en, this message translates to:
  /// **'Stop at {offAbove}%'**
  String zoneThresholdStopAt({required int offAbove});

  /// No description provided for @zoneThresholdSemantics.
  ///
  /// In en, this message translates to:
  /// **'Zone {zone} soil moisture {pct} percent. Water below {onBelow}, stop at {offAbove}.'**
  String zoneThresholdSemantics({
    required int zone,
    required int pct,
    required int onBelow,
    required int offAbove,
  });

  /// No description provided for @zoneSensorRaw.
  ///
  /// In en, this message translates to:
  /// **'Raw reading {raw}'**
  String zoneSensorRaw({required int raw});

  /// No description provided for @zoneSensorInvalidHelper.
  ///
  /// In en, this message translates to:
  /// **'Reading is invalid. Automatic watering for this zone is paused.'**
  String get zoneSensorInvalidHelper;

  /// No description provided for @zonePumpCardTitle.
  ///
  /// In en, this message translates to:
  /// **'Pump'**
  String get zonePumpCardTitle;

  /// No description provided for @zoneStateLabel.
  ///
  /// In en, this message translates to:
  /// **'State'**
  String get zoneStateLabel;

  /// No description provided for @zonePumpRunning.
  ///
  /// In en, this message translates to:
  /// **'Running — {remaining} s left'**
  String zonePumpRunning({required int remaining});

  /// No description provided for @zoneWaitingForDevice.
  ///
  /// In en, this message translates to:
  /// **'Waiting for device…'**
  String get zoneWaitingForDevice;

  /// No description provided for @zoneRunTodayLabel.
  ///
  /// In en, this message translates to:
  /// **'Runtime today'**
  String get zoneRunTodayLabel;

  /// No description provided for @zoneEstLitresLabel.
  ///
  /// In en, this message translates to:
  /// **'Estimated litres today'**
  String get zoneEstLitresLabel;

  /// No description provided for @zoneWaterNow.
  ///
  /// In en, this message translates to:
  /// **'Water now'**
  String get zoneWaterNow;

  /// No description provided for @zoneStop.
  ///
  /// In en, this message translates to:
  /// **'Stop'**
  String get zoneStop;

  /// No description provided for @zoneStopAll.
  ///
  /// In en, this message translates to:
  /// **'Stop watering'**
  String get zoneStopAll;

  /// No description provided for @zoneStopRequested.
  ///
  /// In en, this message translates to:
  /// **'Stop requested — waiting for device'**
  String get zoneStopRequested;

  /// No description provided for @zoneCalibrationTitle.
  ///
  /// In en, this message translates to:
  /// **'Soil calibration (read-only)'**
  String get zoneCalibrationTitle;

  /// No description provided for @zoneCalibrationDry.
  ///
  /// In en, this message translates to:
  /// **'Dry raw value'**
  String get zoneCalibrationDry;

  /// No description provided for @zoneCalibrationWet.
  ///
  /// In en, this message translates to:
  /// **'Wet raw value'**
  String get zoneCalibrationWet;

  /// No description provided for @zoneIrTitle.
  ///
  /// In en, this message translates to:
  /// **'Motion sensor'**
  String get zoneIrTitle;

  /// No description provided for @zoneIrNoMotion.
  ///
  /// In en, this message translates to:
  /// **'No motion detected'**
  String get zoneIrNoMotion;

  /// No description provided for @zoneIrMotion.
  ///
  /// In en, this message translates to:
  /// **'Motion detected — informational only'**
  String get zoneIrMotion;

  /// No description provided for @zoneIrInvalid.
  ///
  /// In en, this message translates to:
  /// **'Motion sensor unavailable'**
  String get zoneIrInvalid;

  /// No description provided for @zoneRulesTitle.
  ///
  /// In en, this message translates to:
  /// **'Automatic rule'**
  String get zoneRulesTitle;

  /// No description provided for @zoneRuleOnBelow.
  ///
  /// In en, this message translates to:
  /// **'Water when moisture is below {onBelow}%'**
  String zoneRuleOnBelow({required int onBelow});

  /// No description provided for @zoneRuleOffAbove.
  ///
  /// In en, this message translates to:
  /// **'Stop at {offAbove}%'**
  String zoneRuleOffAbove({required int offAbove});

  /// No description provided for @zoneRuleMaxRun.
  ///
  /// In en, this message translates to:
  /// **'Maximum run {maxRunS} s'**
  String zoneRuleMaxRun({required int maxRunS});

  /// No description provided for @zoneRuleCooldown.
  ///
  /// In en, this message translates to:
  /// **'Cooldown {cooldownS} s'**
  String zoneRuleCooldown({required int cooldownS});

  /// No description provided for @zoneRuleDaily.
  ///
  /// In en, this message translates to:
  /// **'Daily limit {dailyS} s'**
  String zoneRuleDaily({required int dailyS});

  /// No description provided for @zoneRunSheetTitle.
  ///
  /// In en, this message translates to:
  /// **'Water Zone {zone}'**
  String zoneRunSheetTitle({required int zone});

  /// No description provided for @zoneRunSheetContext.
  ///
  /// In en, this message translates to:
  /// **'Soil moisture {pct}% · Auto threshold: water below {onBelow}%'**
  String zoneRunSheetContext({required int pct, required int onBelow});

  /// No description provided for @zoneRunSheetContextNoSensor.
  ///
  /// In en, this message translates to:
  /// **'Soil moisture unavailable · Auto threshold: water below {onBelow}%'**
  String zoneRunSheetContextNoSensor({required int onBelow});

  /// No description provided for @runDurationLabel.
  ///
  /// In en, this message translates to:
  /// **'Duration'**
  String get runDurationLabel;

  /// No description provided for @runDurationSeconds.
  ///
  /// In en, this message translates to:
  /// **'{seconds} s'**
  String runDurationSeconds({required int seconds});

  /// No description provided for @runSheetHelper.
  ///
  /// In en, this message translates to:
  /// **'Pump stops automatically when the time ends. Maximum manual run is {max} seconds.'**
  String runSheetHelper({required int max});

  /// No description provided for @runSheetStart.
  ///
  /// In en, this message translates to:
  /// **'Start watering for {seconds} s'**
  String runSheetStart({required int seconds});

  /// No description provided for @runSheetBlockedRainLow.
  ///
  /// In en, this message translates to:
  /// **'Rain tank is low — watering is disabled.'**
  String get runSheetBlockedRainLow;

  /// No description provided for @runSheetBlockedEstop.
  ///
  /// In en, this message translates to:
  /// **'Emergency stop is engaged — watering is disabled.'**
  String get runSheetBlockedEstop;

  /// No description provided for @runSheetBlockedExpander.
  ///
  /// In en, this message translates to:
  /// **'Control expander fault — watering is disabled.'**
  String get runSheetBlockedExpander;

  /// No description provided for @runSheetBlockedOffline.
  ///
  /// In en, this message translates to:
  /// **'You\'re offline — watering needs a connection.'**
  String get runSheetBlockedOffline;

  /// No description provided for @runSheetBlockedDeviceOffline.
  ///
  /// In en, this message translates to:
  /// **'The device is offline — watering is unavailable until it reconnects.'**
  String get runSheetBlockedDeviceOffline;

  /// No description provided for @runSheetBlockedMaintenance.
  ///
  /// In en, this message translates to:
  /// **'Maintenance mode — manual watering is unavailable.'**
  String get runSheetBlockedMaintenance;

  /// No description provided for @runSheetBlockedModeUnknown.
  ///
  /// In en, this message translates to:
  /// **'Device mode is unavailable — watering is disabled.'**
  String get runSheetBlockedModeUnknown;

  /// No description provided for @runSheetBlockedAlreadyRunning.
  ///
  /// In en, this message translates to:
  /// **'This zone is already running.'**
  String get runSheetBlockedAlreadyRunning;

  /// No description provided for @runSheetBlockedNotPermitted.
  ///
  /// In en, this message translates to:
  /// **'You don\'t have permission to water.'**
  String get runSheetBlockedNotPermitted;

  /// No description provided for @runSheetBlockedClock.
  ///
  /// In en, this message translates to:
  /// **'Controller time is not synchronised — watering is disabled.'**
  String get runSheetBlockedClock;

  /// No description provided for @runSheetBlockedDailyLimit.
  ///
  /// In en, this message translates to:
  /// **'Daily limit reached — watering is disabled.'**
  String get runSheetBlockedDailyLimit;

  /// No description provided for @runSheetSensorInvalidNote.
  ///
  /// In en, this message translates to:
  /// **'Soil sensor reading is unavailable. Manual watering is still allowed — water by eye.'**
  String get runSheetSensorInvalidNote;

  /// No description provided for @commandSending.
  ///
  /// In en, this message translates to:
  /// **'Sending…'**
  String get commandSending;

  /// No description provided for @commandCompleted.
  ///
  /// In en, this message translates to:
  /// **'Completed'**
  String get commandCompleted;

  /// No description provided for @commandRejectedTitle.
  ///
  /// In en, this message translates to:
  /// **'Pump didn\'t start'**
  String get commandRejectedTitle;

  /// No description provided for @commandFailedTitle.
  ///
  /// In en, this message translates to:
  /// **'Action failed'**
  String get commandFailedTitle;

  /// No description provided for @commandTimedOut.
  ///
  /// In en, this message translates to:
  /// **'Timed out — check device'**
  String get commandTimedOut;

  /// No description provided for @commandPumpNotStartedRainLow.
  ///
  /// In en, this message translates to:
  /// **'Pump didn\'t start: the rain tank is low.'**
  String get commandPumpNotStartedRainLow;

  /// No description provided for @commandRejectedReason.
  ///
  /// In en, this message translates to:
  /// **'Pump didn\'t start: {reason}.'**
  String commandRejectedReason({required String reason});

  /// No description provided for @commandStopped.
  ///
  /// In en, this message translates to:
  /// **'Stopped'**
  String get commandStopped;

  /// No description provided for @commandModePending.
  ///
  /// In en, this message translates to:
  /// **'Switching to {mode}…'**
  String commandModePending({required String mode});

  /// No description provided for @commandModeChanged.
  ///
  /// In en, this message translates to:
  /// **'Mode changed to {mode}'**
  String commandModeChanged({required String mode});

  /// No description provided for @commandGenericFailure.
  ///
  /// In en, this message translates to:
  /// **'The action didn\'t complete. Try again.'**
  String get commandGenericFailure;

  /// No description provided for @reasonLowRainWater.
  ///
  /// In en, this message translates to:
  /// **'Rain tank is low'**
  String get reasonLowRainWater;

  /// No description provided for @reasonSumpLow.
  ///
  /// In en, this message translates to:
  /// **'Sump is low'**
  String get reasonSumpLow;

  /// No description provided for @reasonEstop.
  ///
  /// In en, this message translates to:
  /// **'Emergency stop is engaged'**
  String get reasonEstop;

  /// No description provided for @reasonExpanderFault.
  ///
  /// In en, this message translates to:
  /// **'Control expander fault'**
  String get reasonExpanderFault;

  /// No description provided for @reasonDhtInvalid.
  ///
  /// In en, this message translates to:
  /// **'Air sensor unavailable'**
  String get reasonDhtInvalid;

  /// No description provided for @reasonSensorInvalid.
  ///
  /// In en, this message translates to:
  /// **'Soil sensor unavailable'**
  String get reasonSensorInvalid;

  /// No description provided for @reasonDeviceOffline.
  ///
  /// In en, this message translates to:
  /// **'Device is offline'**
  String get reasonDeviceOffline;

  /// No description provided for @reasonCommandExpired.
  ///
  /// In en, this message translates to:
  /// **'Command expired'**
  String get reasonCommandExpired;

  /// No description provided for @reasonClockUnsynced.
  ///
  /// In en, this message translates to:
  /// **'Time not synchronised'**
  String get reasonClockUnsynced;

  /// No description provided for @reasonAlreadyRunning.
  ///
  /// In en, this message translates to:
  /// **'Already running'**
  String get reasonAlreadyRunning;

  /// No description provided for @reasonModeNotAllowed.
  ///
  /// In en, this message translates to:
  /// **'Not allowed in this mode'**
  String get reasonModeNotAllowed;

  /// No description provided for @reasonDurationExceedsLimit.
  ///
  /// In en, this message translates to:
  /// **'Too long for manual run'**
  String get reasonDurationExceedsLimit;

  /// No description provided for @reasonInvalidParams.
  ///
  /// In en, this message translates to:
  /// **'Invalid request'**
  String get reasonInvalidParams;

  /// No description provided for @reasonCompletionTimeout.
  ///
  /// In en, this message translates to:
  /// **'Device did not confirm completion'**
  String get reasonCompletionTimeout;

  /// No description provided for @reasonLivestockProtected.
  ///
  /// In en, this message translates to:
  /// **'Disabled while live stock is configured'**
  String get reasonLivestockProtected;

  /// No description provided for @reasonDailyLimit.
  ///
  /// In en, this message translates to:
  /// **'Daily limit reached'**
  String get reasonDailyLimit;

  /// No description provided for @reasonCooldown.
  ///
  /// In en, this message translates to:
  /// **'Cooling down'**
  String get reasonCooldown;

  /// No description provided for @reasonGeneric.
  ///
  /// In en, this message translates to:
  /// **'Something went wrong'**
  String get reasonGeneric;

  /// No description provided for @errOfflineTitle.
  ///
  /// In en, this message translates to:
  /// **'You\'re offline'**
  String get errOfflineTitle;

  /// No description provided for @errOfflineBody.
  ///
  /// In en, this message translates to:
  /// **'Check your connection and try again. Saved data is still available.'**
  String get errOfflineBody;

  /// No description provided for @errUnauthenticatedTitle.
  ///
  /// In en, this message translates to:
  /// **'Session expired'**
  String get errUnauthenticatedTitle;

  /// No description provided for @errUnauthenticatedBody.
  ///
  /// In en, this message translates to:
  /// **'Sign in again to continue.'**
  String get errUnauthenticatedBody;

  /// No description provided for @errForbiddenTitle.
  ///
  /// In en, this message translates to:
  /// **'Not allowed'**
  String get errForbiddenTitle;

  /// No description provided for @errForbiddenBody.
  ///
  /// In en, this message translates to:
  /// **'You don\'t have permission for this action.'**
  String get errForbiddenBody;

  /// No description provided for @errNotFoundTitle.
  ///
  /// In en, this message translates to:
  /// **'Not available'**
  String get errNotFoundTitle;

  /// No description provided for @errNotFoundBody.
  ///
  /// In en, this message translates to:
  /// **'This record is no longer available. Refresh and try again.'**
  String get errNotFoundBody;

  /// No description provided for @errConflictTitle.
  ///
  /// In en, this message translates to:
  /// **'Something changed'**
  String get errConflictTitle;

  /// No description provided for @errConflictBody.
  ///
  /// In en, this message translates to:
  /// **'The data changed before your action finished. Refresh and try again.'**
  String get errConflictBody;

  /// No description provided for @errValidationTitle.
  ///
  /// In en, this message translates to:
  /// **'Check the details'**
  String get errValidationTitle;

  /// No description provided for @errValidationBody.
  ///
  /// In en, this message translates to:
  /// **'Some values are not valid. Check the form and try again.'**
  String get errValidationBody;

  /// No description provided for @errWaterTestRangeTitle.
  ///
  /// In en, this message translates to:
  /// **'Value out of range'**
  String get errWaterTestRangeTitle;

  /// No description provided for @errWaterTestRangeBody.
  ///
  /// In en, this message translates to:
  /// **'Check the test values: pH 0–14, ammonia 0–8 ppm, nitrite 0–5 ppm.'**
  String get errWaterTestRangeBody;

  /// No description provided for @errDeviceOfflineTitle.
  ///
  /// In en, this message translates to:
  /// **'Device is offline'**
  String get errDeviceOfflineTitle;

  /// No description provided for @errDeviceOfflineBody.
  ///
  /// In en, this message translates to:
  /// **'The device is offline. Controls are unavailable until it reconnects.'**
  String get errDeviceOfflineBody;

  /// No description provided for @errLivestockProtectedTitle.
  ///
  /// In en, this message translates to:
  /// **'Disabled for live stock'**
  String get errLivestockProtectedTitle;

  /// No description provided for @errLivestockProtectedBody.
  ///
  /// In en, this message translates to:
  /// **'This action is disabled while live stock is configured.'**
  String get errLivestockProtectedBody;

  /// No description provided for @errCommandExpiredTitle.
  ///
  /// In en, this message translates to:
  /// **'Command expired'**
  String get errCommandExpiredTitle;

  /// No description provided for @errCommandExpiredBody.
  ///
  /// In en, this message translates to:
  /// **'The device did not receive the request in time. Check the connection and try again.'**
  String get errCommandExpiredBody;

  /// No description provided for @errRateLimitedTitle.
  ///
  /// In en, this message translates to:
  /// **'Too many requests'**
  String get errRateLimitedTitle;

  /// No description provided for @errRateLimitedBody.
  ///
  /// In en, this message translates to:
  /// **'Wait a moment and try again.'**
  String get errRateLimitedBody;

  /// No description provided for @errInternalTitle.
  ///
  /// In en, this message translates to:
  /// **'Something went wrong'**
  String get errInternalTitle;

  /// No description provided for @errInternalBody.
  ///
  /// In en, this message translates to:
  /// **'Try again. If this keeps happening, contact support with code {code}.'**
  String errInternalBody({required String code});

  /// No description provided for @errEmailNotConfirmedTitle.
  ///
  /// In en, this message translates to:
  /// **'Email not confirmed'**
  String get errEmailNotConfirmedTitle;

  /// No description provided for @errEmailNotConfirmedBody.
  ///
  /// In en, this message translates to:
  /// **'This account\'s email is not confirmed yet. Ask your farm administrator for help.'**
  String get errEmailNotConfirmedBody;

  /// No description provided for @errDurationBody.
  ///
  /// In en, this message translates to:
  /// **'Manual watering is limited to {max} seconds.'**
  String errDurationBody({required int max});

  /// No description provided for @errModeNotAllowedBody.
  ///
  /// In en, this message translates to:
  /// **'This action isn\'t allowed in the device\'s current mode.'**
  String get errModeNotAllowedBody;

  /// No description provided for @errAlreadyRunningBody.
  ///
  /// In en, this message translates to:
  /// **'This zone or actuator is already running.'**
  String get errAlreadyRunningBody;

  /// No description provided for @errClockBody.
  ///
  /// In en, this message translates to:
  /// **'Scheduled watering is paused until the controller gets the time.'**
  String get errClockBody;

  /// No description provided for @errReasonGenericBody.
  ///
  /// In en, this message translates to:
  /// **'Try again. If it keeps happening, check the connection to the device.'**
  String get errReasonGenericBody;

  /// No description provided for @errUnknownTitle.
  ///
  /// In en, this message translates to:
  /// **'Something went wrong'**
  String get errUnknownTitle;

  /// No description provided for @errUnknownBody.
  ///
  /// In en, this message translates to:
  /// **'Please try again.'**
  String get errUnknownBody;

  /// No description provided for @supportCodeLabel.
  ///
  /// In en, this message translates to:
  /// **'Support code: {code}'**
  String supportCodeLabel({required String code});

  /// No description provided for @alertsFilterAll.
  ///
  /// In en, this message translates to:
  /// **'All'**
  String get alertsFilterAll;

  /// No description provided for @alertsFilterOpen.
  ///
  /// In en, this message translates to:
  /// **'Open'**
  String get alertsFilterOpen;

  /// No description provided for @alertsFilterCritical.
  ///
  /// In en, this message translates to:
  /// **'Critical'**
  String get alertsFilterCritical;

  /// No description provided for @alertsFilterWarning.
  ///
  /// In en, this message translates to:
  /// **'Warning'**
  String get alertsFilterWarning;

  /// No description provided for @alertsFilterResolved.
  ///
  /// In en, this message translates to:
  /// **'Resolved'**
  String get alertsFilterResolved;

  /// No description provided for @alertsEmptyTitle.
  ///
  /// In en, this message translates to:
  /// **'No alerts'**
  String get alertsEmptyTitle;

  /// No description provided for @alertsEmptyBody.
  ///
  /// In en, this message translates to:
  /// **'Your farm is steady. New alerts will appear here.'**
  String get alertsEmptyBody;

  /// No description provided for @alertStatusOpen.
  ///
  /// In en, this message translates to:
  /// **'Open'**
  String get alertStatusOpen;

  /// No description provided for @alertStatusAcknowledged.
  ///
  /// In en, this message translates to:
  /// **'Acknowledged'**
  String get alertStatusAcknowledged;

  /// No description provided for @alertStatusResolved.
  ///
  /// In en, this message translates to:
  /// **'Resolved'**
  String get alertStatusResolved;

  /// No description provided for @alertSeverityCritical.
  ///
  /// In en, this message translates to:
  /// **'Critical'**
  String get alertSeverityCritical;

  /// No description provided for @alertSeverityWarning.
  ///
  /// In en, this message translates to:
  /// **'Warning'**
  String get alertSeverityWarning;

  /// No description provided for @alertSeverityInfo.
  ///
  /// In en, this message translates to:
  /// **'Info'**
  String get alertSeverityInfo;

  /// No description provided for @alertDetailTitle.
  ///
  /// In en, this message translates to:
  /// **'Alert details'**
  String get alertDetailTitle;

  /// No description provided for @alertOpenedAt.
  ///
  /// In en, this message translates to:
  /// **'Opened {time}'**
  String alertOpenedAt({required String time});

  /// No description provided for @alertResolvedAt.
  ///
  /// In en, this message translates to:
  /// **'Resolved {time}'**
  String alertResolvedAt({required String time});

  /// No description provided for @alertAcknowledgedByYou.
  ///
  /// In en, this message translates to:
  /// **'Acknowledged by you · waiting for condition to clear'**
  String get alertAcknowledgedByYou;

  /// No description provided for @alertAcknowledgeButton.
  ///
  /// In en, this message translates to:
  /// **'Acknowledge'**
  String get alertAcknowledgeButton;

  /// No description provided for @alertAcknowledgedToast.
  ///
  /// In en, this message translates to:
  /// **'Alert acknowledged'**
  String get alertAcknowledgedToast;

  /// No description provided for @alertWhatHappened.
  ///
  /// In en, this message translates to:
  /// **'What happened'**
  String get alertWhatHappened;

  /// No description provided for @alertWhatSystemDid.
  ///
  /// In en, this message translates to:
  /// **'What the system did'**
  String get alertWhatSystemDid;

  /// No description provided for @alertWhatToDo.
  ///
  /// In en, this message translates to:
  /// **'What to do'**
  String get alertWhatToDo;

  /// No description provided for @alertContextTitle.
  ///
  /// In en, this message translates to:
  /// **'Details'**
  String get alertContextTitle;

  /// No description provided for @alertContextZone.
  ///
  /// In en, this message translates to:
  /// **'Zone {zone}'**
  String alertContextZone({required int zone});

  /// No description provided for @alertContextValue.
  ///
  /// In en, this message translates to:
  /// **'Measured value: {value}'**
  String alertContextValue({required String value});

  /// No description provided for @alertContextRange.
  ///
  /// In en, this message translates to:
  /// **'Expected range: {min}–{max}'**
  String alertContextRange({required String min, required String max});

  /// No description provided for @alertContextLimit.
  ///
  /// In en, this message translates to:
  /// **'Limit: {max}'**
  String alertContextLimit({required String max});

  /// No description provided for @alertCheckPowerWifi.
  ///
  /// In en, this message translates to:
  /// **'Check power and Wi-Fi at the control box.'**
  String get alertCheckPowerWifi;

  /// No description provided for @alertViewWaterTest.
  ///
  /// In en, this message translates to:
  /// **'View water test'**
  String get alertViewWaterTest;

  /// No description provided for @alertViewAlert.
  ///
  /// In en, this message translates to:
  /// **'View alert'**
  String get alertViewAlert;

  /// No description provided for @alertGuidanceOnly.
  ///
  /// In en, this message translates to:
  /// **'Guidance only — follow your local extension or test-kit instructions.'**
  String get alertGuidanceOnly;

  /// No description provided for @alertMoreAlerts.
  ///
  /// In en, this message translates to:
  /// **'+{count} more'**
  String alertMoreAlerts({required int count});

  /// No description provided for @alertLowRainWaterTitle.
  ///
  /// In en, this message translates to:
  /// **'Rain tank is low'**
  String get alertLowRainWaterTitle;

  /// No description provided for @alertLowRainWaterBody.
  ///
  /// In en, this message translates to:
  /// **'Irrigation is paused to protect the pump. Refill the rain tank.'**
  String get alertLowRainWaterBody;

  /// No description provided for @alertLowRainWaterSystemDid.
  ///
  /// In en, this message translates to:
  /// **'All irrigation was stopped and new watering requests are rejected until the tank is refilled.'**
  String get alertLowRainWaterSystemDid;

  /// No description provided for @alertLowRainWaterWhatToDo.
  ///
  /// In en, this message translates to:
  /// **'Refill the rain tank. Irrigation resumes when the float reads OK for 5 seconds.'**
  String get alertLowRainWaterWhatToDo;

  /// No description provided for @alertSumpLowTitle.
  ///
  /// In en, this message translates to:
  /// **'Sump is low'**
  String get alertSumpLowTitle;

  /// No description provided for @alertSumpLowBody.
  ///
  /// In en, this message translates to:
  /// **'The return pump is paused to protect it. Check the aquaponics sump water level.'**
  String get alertSumpLowBody;

  /// No description provided for @alertSumpLowSystemDid.
  ///
  /// In en, this message translates to:
  /// **'The return pump was stopped to protect it from running dry.'**
  String get alertSumpLowSystemDid;

  /// No description provided for @alertSumpLowWhatToDo.
  ///
  /// In en, this message translates to:
  /// **'Check the aquaponics sump water level. The return pump resumes when the float reads OK for 5 seconds.'**
  String get alertSumpLowWhatToDo;

  /// No description provided for @alertEstopTitle.
  ///
  /// In en, this message translates to:
  /// **'Emergency stop is engaged'**
  String get alertEstopTitle;

  /// No description provided for @alertEstopBody.
  ///
  /// In en, this message translates to:
  /// **'Pumps and mist maker are stopped. Aerator remains on. Release the stop and check the system before restarting.'**
  String get alertEstopBody;

  /// No description provided for @alertEstopSystemDid.
  ///
  /// In en, this message translates to:
  /// **'Pumps, mist and the return pump are stopped. The aerator stays on.'**
  String get alertEstopSystemDid;

  /// No description provided for @alertEstopWhatToDo.
  ///
  /// In en, this message translates to:
  /// **'Release the emergency stop and check the system before restarting.'**
  String get alertEstopWhatToDo;

  /// No description provided for @alertDeviceOfflineTitle.
  ///
  /// In en, this message translates to:
  /// **'Device is offline'**
  String get alertDeviceOfflineTitle;

  /// No description provided for @alertDeviceOfflineBody.
  ///
  /// In en, this message translates to:
  /// **'Check power and Wi-Fi at the control box. Live controls are unavailable until it reconnects.'**
  String get alertDeviceOfflineBody;

  /// No description provided for @alertDeviceOfflineSystemDid.
  ///
  /// In en, this message translates to:
  /// **'Live controls are disabled until the controller reconnects.'**
  String get alertDeviceOfflineSystemDid;

  /// No description provided for @alertDeviceOfflineWhatToDo.
  ///
  /// In en, this message translates to:
  /// **'Check power and Wi-Fi at the control box.'**
  String get alertDeviceOfflineWhatToDo;

  /// No description provided for @alertSoilSensorFaultTitle.
  ///
  /// In en, this message translates to:
  /// **'Soil sensor unavailable'**
  String get alertSoilSensorFaultTitle;

  /// No description provided for @alertSoilSensorFaultBody.
  ///
  /// In en, this message translates to:
  /// **'Zone {zone} moisture reading is invalid. Automatic watering for this zone is paused.'**
  String alertSoilSensorFaultBody({required int zone});

  /// No description provided for @alertSoilSensorFaultBodyAny.
  ///
  /// In en, this message translates to:
  /// **'One or more zone moisture readings are invalid. Automatic watering for those zones is paused.'**
  String get alertSoilSensorFaultBodyAny;

  /// No description provided for @alertSoilSensorFaultSystemDid.
  ///
  /// In en, this message translates to:
  /// **'Automatic watering for the affected zone is paused. Manual watering is still allowed.'**
  String get alertSoilSensorFaultSystemDid;

  /// No description provided for @alertSoilSensorFaultWhatToDo.
  ///
  /// In en, this message translates to:
  /// **'Check the soil probe connection. Readings resume when the sensor is valid again.'**
  String get alertSoilSensorFaultWhatToDo;

  /// No description provided for @alertDhtFaultTitle.
  ///
  /// In en, this message translates to:
  /// **'Air sensor unavailable'**
  String get alertDhtFaultTitle;

  /// No description provided for @alertDhtFaultBody.
  ///
  /// In en, this message translates to:
  /// **'Mist automation is paused because air temperature and humidity cannot be read.'**
  String get alertDhtFaultBody;

  /// No description provided for @alertDhtFaultSystemDid.
  ///
  /// In en, this message translates to:
  /// **'Mist automation is paused.'**
  String get alertDhtFaultSystemDid;

  /// No description provided for @alertDhtFaultWhatToDo.
  ///
  /// In en, this message translates to:
  /// **'Check the air sensor connection in the control box.'**
  String get alertDhtFaultWhatToDo;

  /// No description provided for @alertTankTempHighTitle.
  ///
  /// In en, this message translates to:
  /// **'Fish tank is too warm'**
  String get alertTankTempHighTitle;

  /// No description provided for @alertTankTempHighBody.
  ///
  /// In en, this message translates to:
  /// **'Tank is {value} °C — above your {max} °C range. Check shade and aeration.'**
  String alertTankTempHighBody({required String value, required String max});

  /// No description provided for @alertTankTempLowTitle.
  ///
  /// In en, this message translates to:
  /// **'Fish tank is too cool'**
  String get alertTankTempLowTitle;

  /// No description provided for @alertTankTempLowBody.
  ///
  /// In en, this message translates to:
  /// **'Tank is {value} °C — below your {min} °C range. Check the range for your fish.'**
  String alertTankTempLowBody({required String value, required String min});

  /// No description provided for @alertTankTempSystemDid.
  ///
  /// In en, this message translates to:
  /// **'A warning was raised. There is no automatic heating or cooling.'**
  String get alertTankTempSystemDid;

  /// No description provided for @alertTankTempWhatToDo.
  ///
  /// In en, this message translates to:
  /// **'Check shade, aeration and the safe temperature range for your fish.'**
  String get alertTankTempWhatToDo;

  /// No description provided for @alertTankTempSensorFaultTitle.
  ///
  /// In en, this message translates to:
  /// **'Fish tank sensor unavailable'**
  String get alertTankTempSensorFaultTitle;

  /// No description provided for @alertTankTempSensorFaultBody.
  ///
  /// In en, this message translates to:
  /// **'Tank temperature cannot be read. Temperature warnings are paused.'**
  String get alertTankTempSensorFaultBody;

  /// No description provided for @alertTankTempSensorFaultSystemDid.
  ///
  /// In en, this message translates to:
  /// **'Temperature warnings are paused.'**
  String get alertTankTempSensorFaultSystemDid;

  /// No description provided for @alertTankTempSensorFaultWhatToDo.
  ///
  /// In en, this message translates to:
  /// **'Check the tank temperature sensor connection.'**
  String get alertTankTempSensorFaultWhatToDo;

  /// No description provided for @alertIoExpanderFaultTitle.
  ///
  /// In en, this message translates to:
  /// **'Control expander fault'**
  String get alertIoExpanderFaultTitle;

  /// No description provided for @alertIoExpanderFaultBody.
  ///
  /// In en, this message translates to:
  /// **'Return-pump control is unavailable. Aerator remains fail-safe on. Check the control box wiring.'**
  String get alertIoExpanderFaultBody;

  /// No description provided for @alertIoExpanderFaultSystemDid.
  ///
  /// In en, this message translates to:
  /// **'All pumps and mist are blocked. The aerator stays on through its fail-safe wiring.'**
  String get alertIoExpanderFaultSystemDid;

  /// No description provided for @alertIoExpanderFaultWhatToDo.
  ///
  /// In en, this message translates to:
  /// **'Check the control box wiring and the I²C expander connection.'**
  String get alertIoExpanderFaultWhatToDo;

  /// No description provided for @alertClockUnsyncedTitle.
  ///
  /// In en, this message translates to:
  /// **'Time not synchronised'**
  String get alertClockUnsyncedTitle;

  /// No description provided for @alertClockUnsyncedBody.
  ///
  /// In en, this message translates to:
  /// **'Scheduled watering is paused until the controller gets the time.'**
  String get alertClockUnsyncedBody;

  /// No description provided for @alertClockUnsyncedSystemDid.
  ///
  /// In en, this message translates to:
  /// **'Scheduled watering is paused and commands are rejected.'**
  String get alertClockUnsyncedSystemDid;

  /// No description provided for @alertClockUnsyncedWhatToDo.
  ///
  /// In en, this message translates to:
  /// **'Check the controller\'s network connection so it can get the time.'**
  String get alertClockUnsyncedWhatToDo;

  /// No description provided for @alertWaterPhTitle.
  ///
  /// In en, this message translates to:
  /// **'pH outside your range'**
  String get alertWaterPhTitle;

  /// No description provided for @alertWaterPhBody.
  ///
  /// In en, this message translates to:
  /// **'Measured {value} — your range is {min}–{max}. Check with your test kit and local guidance.'**
  String alertWaterPhBody({
    required String value,
    required String min,
    required String max,
  });

  /// No description provided for @alertWaterAmmoniaTitle.
  ///
  /// In en, this message translates to:
  /// **'Ammonia outside your range'**
  String get alertWaterAmmoniaTitle;

  /// No description provided for @alertWaterAmmoniaBody.
  ///
  /// In en, this message translates to:
  /// **'Measured {value} ppm — your limit is {max} ppm. Follow local extension guidance before adding fish.'**
  String alertWaterAmmoniaBody({required String value, required String max});

  /// No description provided for @alertWaterNitriteTitle.
  ///
  /// In en, this message translates to:
  /// **'Nitrite outside your range'**
  String get alertWaterNitriteTitle;

  /// No description provided for @alertWaterNitriteBody.
  ///
  /// In en, this message translates to:
  /// **'Measured {value} ppm — your limit is {max} ppm. Follow local extension guidance before adding fish.'**
  String alertWaterNitriteBody({required String value, required String max});

  /// No description provided for @alertWaterSystemDid.
  ///
  /// In en, this message translates to:
  /// **'A water-quality warning was recorded with this test. No water was added to the fish tank.'**
  String get alertWaterSystemDid;

  /// No description provided for @alertUnknownTitle.
  ///
  /// In en, this message translates to:
  /// **'Alert'**
  String get alertUnknownTitle;

  /// No description provided for @alertUnknownBody.
  ///
  /// In en, this message translates to:
  /// **'An alert was raised for your farm. Open it for details.'**
  String get alertUnknownBody;

  /// No description provided for @alertUnknownSystemDid.
  ///
  /// In en, this message translates to:
  /// **'The alert was recorded.'**
  String get alertUnknownSystemDid;

  /// No description provided for @alertUnknownWhatToDo.
  ///
  /// In en, this message translates to:
  /// **'Check the farm status and try again.'**
  String get alertUnknownWhatToDo;

  /// No description provided for @waterTitle.
  ///
  /// In en, this message translates to:
  /// **'Water'**
  String get waterTitle;

  /// No description provided for @waterModelFishBadge.
  ///
  /// In en, this message translates to:
  /// **'Model fish'**
  String get waterModelFishBadge;

  /// No description provided for @waterSafetyRainNotFishReady.
  ///
  /// In en, this message translates to:
  /// **'Rainwater is not fish-ready. Test it before any use with fish. This app will not top up the fish tank automatically.'**
  String get waterSafetyRainNotFishReady;

  /// No description provided for @waterSourcesTitle.
  ///
  /// In en, this message translates to:
  /// **'Water sources & fish loop'**
  String get waterSourcesTitle;

  /// No description provided for @waterRainTank.
  ///
  /// In en, this message translates to:
  /// **'Rain tank'**
  String get waterRainTank;

  /// No description provided for @waterFishTankTemp.
  ///
  /// In en, this message translates to:
  /// **'Fish tank temperature'**
  String get waterFishTankTemp;

  /// No description provided for @waterFishTempWithin.
  ///
  /// In en, this message translates to:
  /// **'{tempC} °C · within {min}–{max} °C'**
  String waterFishTempWithin({
    required String tempC,
    required String min,
    required String max,
  });

  /// No description provided for @waterFishTempAbove.
  ///
  /// In en, this message translates to:
  /// **'{tempC} °C · above {min}–{max} °C'**
  String waterFishTempAbove({
    required String tempC,
    required String min,
    required String max,
  });

  /// No description provided for @waterFishTempBelow.
  ///
  /// In en, this message translates to:
  /// **'{tempC} °C · below {min}–{max} °C'**
  String waterFishTempBelow({
    required String tempC,
    required String min,
    required String max,
  });

  /// No description provided for @waterFishTempUnavailable.
  ///
  /// In en, this message translates to:
  /// **'Temperature unavailable'**
  String get waterFishTempUnavailable;

  /// No description provided for @waterFishBandHelper.
  ///
  /// In en, this message translates to:
  /// **'Indicative for model fish — set range for your species.'**
  String get waterFishBandHelper;

  /// No description provided for @waterSump.
  ///
  /// In en, this message translates to:
  /// **'Sump'**
  String get waterSump;

  /// No description provided for @waterEstop.
  ///
  /// In en, this message translates to:
  /// **'Emergency stop'**
  String get waterEstop;

  /// No description provided for @waterReturnPump.
  ///
  /// In en, this message translates to:
  /// **'Return pump'**
  String get waterReturnPump;

  /// No description provided for @waterAerator.
  ///
  /// In en, this message translates to:
  /// **'Aerator'**
  String get waterAerator;

  /// No description provided for @waterStatusOk.
  ///
  /// In en, this message translates to:
  /// **'OK'**
  String get waterStatusOk;

  /// No description provided for @waterStatusLow.
  ///
  /// In en, this message translates to:
  /// **'Low'**
  String get waterStatusLow;

  /// No description provided for @waterStatusEngaged.
  ///
  /// In en, this message translates to:
  /// **'Engaged'**
  String get waterStatusEngaged;

  /// No description provided for @waterStatusOn.
  ///
  /// In en, this message translates to:
  /// **'On'**
  String get waterStatusOn;

  /// No description provided for @waterStatusOff.
  ///
  /// In en, this message translates to:
  /// **'Off'**
  String get waterStatusOff;

  /// No description provided for @waterStatusPaused.
  ///
  /// In en, this message translates to:
  /// **'Paused for maintenance'**
  String get waterStatusPaused;

  /// No description provided for @waterStatusUnavailable.
  ///
  /// In en, this message translates to:
  /// **'Unavailable'**
  String get waterStatusUnavailable;

  /// No description provided for @waterQualityTitle.
  ///
  /// In en, this message translates to:
  /// **'Water quality'**
  String get waterQualityTitle;

  /// No description provided for @waterLatestTestTitle.
  ///
  /// In en, this message translates to:
  /// **'Latest test'**
  String get waterLatestTestTitle;

  /// No description provided for @waterNoTestsTitle.
  ///
  /// In en, this message translates to:
  /// **'No water tests yet'**
  String get waterNoTestsTitle;

  /// No description provided for @waterNoTestsBody.
  ///
  /// In en, this message translates to:
  /// **'Log your first test to start a record.'**
  String get waterNoTestsBody;

  /// No description provided for @waterRecentTestsTitle.
  ///
  /// In en, this message translates to:
  /// **'Recent tests'**
  String get waterRecentTestsTitle;

  /// No description provided for @waterTestSaved.
  ///
  /// In en, this message translates to:
  /// **'Water test saved.'**
  String get waterTestSaved;

  /// No description provided for @waterSaveOffline.
  ///
  /// In en, this message translates to:
  /// **'Connect to the internet to save a water test.'**
  String get waterSaveOffline;

  /// No description provided for @waterGuidanceTitle.
  ///
  /// In en, this message translates to:
  /// **'What to do'**
  String get waterGuidanceTitle;

  /// No description provided for @waterGuidanceOnly.
  ///
  /// In en, this message translates to:
  /// **'Guidance only — follow your local extension or test-kit instructions.'**
  String get waterGuidanceOnly;

  /// No description provided for @waterTestDemoSeeded.
  ///
  /// In en, this message translates to:
  /// **'Demo — seeded'**
  String get waterTestDemoSeeded;

  /// No description provided for @waterLogTestAction.
  ///
  /// In en, this message translates to:
  /// **'Log water test'**
  String get waterLogTestAction;

  /// No description provided for @waterRangePh.
  ///
  /// In en, this message translates to:
  /// **'Your range: {min}–{max}'**
  String waterRangePh({required String min, required String max});

  /// No description provided for @waterRangeMax.
  ///
  /// In en, this message translates to:
  /// **'Your limit: {max} or lower'**
  String waterRangeMax({required String max});

  /// No description provided for @waterTestDetailTitle.
  ///
  /// In en, this message translates to:
  /// **'Water test'**
  String get waterTestDetailTitle;

  /// No description provided for @waterTestDetailsTitle.
  ///
  /// In en, this message translates to:
  /// **'Test details'**
  String get waterTestDetailsTitle;

  /// No description provided for @waterTestRecordedAt.
  ///
  /// In en, this message translates to:
  /// **'Recorded'**
  String get waterTestRecordedAt;

  /// No description provided for @waterTestYourRange.
  ///
  /// In en, this message translates to:
  /// **'Your range'**
  String get waterTestYourRange;

  /// No description provided for @waterTestPh.
  ///
  /// In en, this message translates to:
  /// **'pH'**
  String get waterTestPh;

  /// No description provided for @waterTestAmmonia.
  ///
  /// In en, this message translates to:
  /// **'Ammonia'**
  String get waterTestAmmonia;

  /// No description provided for @waterTestNitrite.
  ///
  /// In en, this message translates to:
  /// **'Nitrite'**
  String get waterTestNitrite;

  /// No description provided for @waterTestTemp.
  ///
  /// In en, this message translates to:
  /// **'Temperature'**
  String get waterTestTemp;

  /// No description provided for @waterTestWithinRange.
  ///
  /// In en, this message translates to:
  /// **'Within range'**
  String get waterTestWithinRange;

  /// No description provided for @waterTestAboveRange.
  ///
  /// In en, this message translates to:
  /// **'Above your range'**
  String get waterTestAboveRange;

  /// No description provided for @waterTestBelowRange.
  ///
  /// In en, this message translates to:
  /// **'Below your range'**
  String get waterTestBelowRange;

  /// No description provided for @waterTestOutOfRange.
  ///
  /// In en, this message translates to:
  /// **'Out of range'**
  String get waterTestOutOfRange;

  /// No description provided for @waterGuidancePh.
  ///
  /// In en, this message translates to:
  /// **'pH is outside 6.5–8.5. Retest and follow your local extension or test-kit instructions.'**
  String get waterGuidancePh;

  /// No description provided for @waterGuidanceAmmonia.
  ///
  /// In en, this message translates to:
  /// **'Ammonia is above 0.25 ppm. Follow local extension guidance before adding fish.'**
  String get waterGuidanceAmmonia;

  /// No description provided for @waterGuidanceNitrite.
  ///
  /// In en, this message translates to:
  /// **'Nitrite is above 0.25 ppm. Follow local extension guidance before adding fish.'**
  String get waterGuidanceNitrite;

  /// No description provided for @waterTestNotFound.
  ///
  /// In en, this message translates to:
  /// **'This water test is no longer available.'**
  String get waterTestNotFound;

  /// No description provided for @logTestTitle.
  ///
  /// In en, this message translates to:
  /// **'Log water test'**
  String get logTestTitle;

  /// No description provided for @logTestDateTime.
  ///
  /// In en, this message translates to:
  /// **'Date & time'**
  String get logTestDateTime;

  /// No description provided for @logTestDateTimeHelper.
  ///
  /// In en, this message translates to:
  /// **'Within the last 7 days and not in the future.'**
  String get logTestDateTimeHelper;

  /// No description provided for @logTestDateTimeError.
  ///
  /// In en, this message translates to:
  /// **'Choose a time within the last 7 days and not in the future.'**
  String get logTestDateTimeError;

  /// No description provided for @logTestPickDateTime.
  ///
  /// In en, this message translates to:
  /// **'Choose date and time'**
  String get logTestPickDateTime;

  /// No description provided for @logTestPhLabel.
  ///
  /// In en, this message translates to:
  /// **'pH'**
  String get logTestPhLabel;

  /// No description provided for @logTestAmmoniaLabel.
  ///
  /// In en, this message translates to:
  /// **'Ammonia (ppm)'**
  String get logTestAmmoniaLabel;

  /// No description provided for @logTestNitriteLabel.
  ///
  /// In en, this message translates to:
  /// **'Nitrite (ppm)'**
  String get logTestNitriteLabel;

  /// No description provided for @logTestTempLabel.
  ///
  /// In en, this message translates to:
  /// **'Temperature (°C, optional)'**
  String get logTestTempLabel;

  /// No description provided for @logTestTempHelper.
  ///
  /// In en, this message translates to:
  /// **'Optional. Allowed range: 0–45 °C.'**
  String get logTestTempHelper;

  /// No description provided for @logTestNotesLabel.
  ///
  /// In en, this message translates to:
  /// **'Notes (optional)'**
  String get logTestNotesLabel;

  /// No description provided for @logTestNotesHelper.
  ///
  /// In en, this message translates to:
  /// **'Up to 500 characters.'**
  String get logTestNotesHelper;

  /// No description provided for @logTestRequired.
  ///
  /// In en, this message translates to:
  /// **'This field is required.'**
  String get logTestRequired;

  /// No description provided for @logTestInvalidNumber.
  ///
  /// In en, this message translates to:
  /// **'Enter a number.'**
  String get logTestInvalidNumber;

  /// No description provided for @logTestRangeError.
  ///
  /// In en, this message translates to:
  /// **'Enter a value between {min} and {max}.'**
  String logTestRangeError({required String min, required String max});

  /// No description provided for @logTestOutOfRangeAbove.
  ///
  /// In en, this message translates to:
  /// **'This will be flagged as above your range.'**
  String get logTestOutOfRangeAbove;

  /// No description provided for @logTestOutOfRangeBelow.
  ///
  /// In en, this message translates to:
  /// **'This will be flagged as below your range.'**
  String get logTestOutOfRangeBelow;

  /// No description provided for @logTestSaveButton.
  ///
  /// In en, this message translates to:
  /// **'Save test'**
  String get logTestSaveButton;

  /// No description provided for @logTestSaving.
  ///
  /// In en, this message translates to:
  /// **'Saving…'**
  String get logTestSaving;

  /// No description provided for @logTestNotesTooLong.
  ///
  /// In en, this message translates to:
  /// **'Notes must be 500 characters or fewer.'**
  String get logTestNotesTooLong;

  /// No description provided for @insightsTitle.
  ///
  /// In en, this message translates to:
  /// **'Insights'**
  String get insightsTitle;

  /// No description provided for @trialListTitle.
  ///
  /// In en, this message translates to:
  /// **'Water trial'**
  String get trialListTitle;

  /// No description provided for @trialStatusRunning.
  ///
  /// In en, this message translates to:
  /// **'Running'**
  String get trialStatusRunning;

  /// No description provided for @trialStatusCompleted.
  ///
  /// In en, this message translates to:
  /// **'Completed'**
  String get trialStatusCompleted;

  /// No description provided for @trialStatusDraft.
  ///
  /// In en, this message translates to:
  /// **'Draft'**
  String get trialStatusDraft;

  /// No description provided for @trialContextDays.
  ///
  /// In en, this message translates to:
  /// **'{historyDays} days + today'**
  String trialContextDays({required int historyDays});

  /// No description provided for @trialSeededChip.
  ///
  /// In en, this message translates to:
  /// **'Demo — seeded history'**
  String get trialSeededChip;

  /// No description provided for @trialDetailTitle.
  ///
  /// In en, this message translates to:
  /// **'Trial'**
  String get trialDetailTitle;

  /// No description provided for @trialCardOpen.
  ///
  /// In en, this message translates to:
  /// **'Open trial'**
  String get trialCardOpen;

  /// No description provided for @trialArmFixed.
  ///
  /// In en, this message translates to:
  /// **'Fixed-time'**
  String get trialArmFixed;

  /// No description provided for @trialArmSensor.
  ///
  /// In en, this message translates to:
  /// **'Sensor-based'**
  String get trialArmSensor;

  /// No description provided for @trialScheduleTitle.
  ///
  /// In en, this message translates to:
  /// **'Schedule'**
  String get trialScheduleTitle;

  /// No description provided for @trialScheduleValue.
  ///
  /// In en, this message translates to:
  /// **'{durationS} s at {times}'**
  String trialScheduleValue({required int durationS, required String times});

  /// No description provided for @trialThresholdsTitle.
  ///
  /// In en, this message translates to:
  /// **'Thresholds'**
  String get trialThresholdsTitle;

  /// No description provided for @trialThresholdsValue.
  ///
  /// In en, this message translates to:
  /// **'{onBelow}% / {offAbove}%'**
  String trialThresholdsValue({required int onBelow, required int offAbove});

  /// No description provided for @trialFlowLabel.
  ///
  /// In en, this message translates to:
  /// **'Flow'**
  String get trialFlowLabel;

  /// No description provided for @trialFlowValue.
  ///
  /// In en, this message translates to:
  /// **'{lpm} L/min'**
  String trialFlowValue({required String lpm});

  /// No description provided for @trialFlowNotCalibrated.
  ///
  /// In en, this message translates to:
  /// **'Not calibrated'**
  String get trialFlowNotCalibrated;

  /// No description provided for @trialRuntimeLabel.
  ///
  /// In en, this message translates to:
  /// **'Total runtime'**
  String get trialRuntimeLabel;

  /// No description provided for @trialEstimatedLitres.
  ///
  /// In en, this message translates to:
  /// **'Estimated litres'**
  String get trialEstimatedLitres;

  /// No description provided for @trialHistoryLabel.
  ///
  /// In en, this message translates to:
  /// **'Seeded history'**
  String get trialHistoryLabel;

  /// No description provided for @trialTodayLive.
  ///
  /// In en, this message translates to:
  /// **'Live today'**
  String get trialTodayLive;

  /// No description provided for @trialTodayTitle.
  ///
  /// In en, this message translates to:
  /// **'Today\'s runtime'**
  String get trialTodayTitle;

  /// No description provided for @trialTodaySeededNote.
  ///
  /// In en, this message translates to:
  /// **'Today\'s runtime uses seeded values.'**
  String get trialTodaySeededNote;

  /// No description provided for @trialStartDateLabel.
  ///
  /// In en, this message translates to:
  /// **'Start date'**
  String get trialStartDateLabel;

  /// No description provided for @trialEndDateLabel.
  ///
  /// In en, this message translates to:
  /// **'End date'**
  String get trialEndDateLabel;

  /// No description provided for @trialDeltaLess.
  ///
  /// In en, this message translates to:
  /// **'Sensor arm used {litres} L less so far (Estimated)'**
  String trialDeltaLess({required String litres});

  /// No description provided for @trialDeltaMore.
  ///
  /// In en, this message translates to:
  /// **'Sensor arm used {litres} L more so far (Estimated)'**
  String trialDeltaMore({required String litres});

  /// No description provided for @trialDeltaSame.
  ///
  /// In en, this message translates to:
  /// **'Both arms used about the same so far (Estimated)'**
  String get trialDeltaSame;

  /// No description provided for @trialDeltaUnavailable.
  ///
  /// In en, this message translates to:
  /// **'Add flow calibration to compare litres.'**
  String get trialDeltaUnavailable;

  /// No description provided for @trialMethodNote.
  ///
  /// In en, this message translates to:
  /// **'Estimated water = pump run time × measured flow rate (L/min). This short trial compares two small beds; it does not prove yield differences.'**
  String get trialMethodNote;

  /// No description provided for @trialLimitationsTitle.
  ///
  /// In en, this message translates to:
  /// **'Limitations'**
  String get trialLimitationsTitle;

  /// No description provided for @trialLimitationsBody.
  ///
  /// In en, this message translates to:
  /// **'Small sample, one site, weather variation, runtime-based estimate. This is not yield advice.'**
  String get trialLimitationsBody;

  /// No description provided for @trialNoTrialTitle.
  ///
  /// In en, this message translates to:
  /// **'No trial yet'**
  String get trialNoTrialTitle;

  /// No description provided for @trialNoTrialBody.
  ///
  /// In en, this message translates to:
  /// **'A trial will appear here when one is set up for this farm.'**
  String get trialNoTrialBody;

  /// No description provided for @moreTitle.
  ///
  /// In en, this message translates to:
  /// **'More'**
  String get moreTitle;

  /// No description provided for @roleLabel.
  ///
  /// In en, this message translates to:
  /// **'Role'**
  String get roleLabel;

  /// No description provided for @roleOwner.
  ///
  /// In en, this message translates to:
  /// **'Owner'**
  String get roleOwner;

  /// No description provided for @roleOperator.
  ///
  /// In en, this message translates to:
  /// **'Operator'**
  String get roleOperator;

  /// No description provided for @roleViewer.
  ///
  /// In en, this message translates to:
  /// **'Viewer'**
  String get roleViewer;

  /// No description provided for @moreDeviceInfo.
  ///
  /// In en, this message translates to:
  /// **'Device info'**
  String get moreDeviceInfo;

  /// No description provided for @moreDeviceInfoSubtitle.
  ///
  /// In en, this message translates to:
  /// **'Controller, firmware and connection'**
  String get moreDeviceInfoSubtitle;

  /// No description provided for @moreAutomations.
  ///
  /// In en, this message translates to:
  /// **'Automations'**
  String get moreAutomations;

  /// No description provided for @moreAutomationsSubtitle.
  ///
  /// In en, this message translates to:
  /// **'Thresholds and limits (read-only)'**
  String get moreAutomationsSubtitle;

  /// No description provided for @moreLanguage.
  ///
  /// In en, this message translates to:
  /// **'Language'**
  String get moreLanguage;

  /// No description provided for @moreLanguageSubtitle.
  ///
  /// In en, this message translates to:
  /// **'App language'**
  String get moreLanguageSubtitle;

  /// No description provided for @moreAppearance.
  ///
  /// In en, this message translates to:
  /// **'Appearance'**
  String get moreAppearance;

  /// No description provided for @moreAppearanceSubtitle.
  ///
  /// In en, this message translates to:
  /// **'Light or dark theme'**
  String get moreAppearanceSubtitle;

  /// No description provided for @moreHelpSafety.
  ///
  /// In en, this message translates to:
  /// **'Help & safety'**
  String get moreHelpSafety;

  /// No description provided for @moreHelpSafetySubtitle.
  ///
  /// In en, this message translates to:
  /// **'Safety notes and how watering works'**
  String get moreHelpSafetySubtitle;

  /// No description provided for @moreAbout.
  ///
  /// In en, this message translates to:
  /// **'About'**
  String get moreAbout;

  /// No description provided for @moreAboutSubtitle.
  ///
  /// In en, this message translates to:
  /// **'App version and environment'**
  String get moreAboutSubtitle;

  /// No description provided for @moreSignOut.
  ///
  /// In en, this message translates to:
  /// **'Sign out'**
  String get moreSignOut;

  /// No description provided for @moreDemoFooter.
  ///
  /// In en, this message translates to:
  /// **'Version {version} · {environment}'**
  String moreDemoFooter({required String version, required String environment});

  /// No description provided for @moreEnvironmentDemo.
  ///
  /// In en, this message translates to:
  /// **'Demo environment'**
  String get moreEnvironmentDemo;

  /// No description provided for @appearanceTitle.
  ///
  /// In en, this message translates to:
  /// **'Appearance'**
  String get appearanceTitle;

  /// No description provided for @appearanceSystem.
  ///
  /// In en, this message translates to:
  /// **'Use device setting'**
  String get appearanceSystem;

  /// No description provided for @appearanceLight.
  ///
  /// In en, this message translates to:
  /// **'Light'**
  String get appearanceLight;

  /// No description provided for @appearanceDark.
  ///
  /// In en, this message translates to:
  /// **'Dark'**
  String get appearanceDark;

  /// No description provided for @signOutConfirmTitle.
  ///
  /// In en, this message translates to:
  /// **'Sign out of Farm Loop?'**
  String get signOutConfirmTitle;

  /// No description provided for @signOutConfirmBody.
  ///
  /// In en, this message translates to:
  /// **'Cached farm data on this phone will be cleared. You will need to sign in again.'**
  String get signOutConfirmBody;

  /// No description provided for @signOutConfirmButton.
  ///
  /// In en, this message translates to:
  /// **'Sign out'**
  String get signOutConfirmButton;

  /// No description provided for @signOutStayButton.
  ///
  /// In en, this message translates to:
  /// **'Stay signed in'**
  String get signOutStayButton;

  /// No description provided for @deviceInfoTitle.
  ///
  /// In en, this message translates to:
  /// **'Device info'**
  String get deviceInfoTitle;

  /// No description provided for @deviceInfoName.
  ///
  /// In en, this message translates to:
  /// **'Device name'**
  String get deviceInfoName;

  /// No description provided for @deviceInfoId.
  ///
  /// In en, this message translates to:
  /// **'Device ID'**
  String get deviceInfoId;

  /// No description provided for @deviceInfoHardwareRev.
  ///
  /// In en, this message translates to:
  /// **'Hardware revision'**
  String get deviceInfoHardwareRev;

  /// No description provided for @deviceInfoFirmware.
  ///
  /// In en, this message translates to:
  /// **'Firmware'**
  String get deviceInfoFirmware;

  /// No description provided for @deviceInfoSource.
  ///
  /// In en, this message translates to:
  /// **'Data source'**
  String get deviceInfoSource;

  /// No description provided for @deviceInfoConnection.
  ///
  /// In en, this message translates to:
  /// **'Connection'**
  String get deviceInfoConnection;

  /// No description provided for @deviceInfoOnline.
  ///
  /// In en, this message translates to:
  /// **'Online'**
  String get deviceInfoOnline;

  /// No description provided for @deviceInfoOffline.
  ///
  /// In en, this message translates to:
  /// **'Offline'**
  String get deviceInfoOffline;

  /// No description provided for @deviceInfoLastSeen.
  ///
  /// In en, this message translates to:
  /// **'Last seen'**
  String get deviceInfoLastSeen;

  /// No description provided for @deviceInfoSignal.
  ///
  /// In en, this message translates to:
  /// **'Wi-Fi signal'**
  String get deviceInfoSignal;

  /// No description provided for @deviceInfoSignalValue.
  ///
  /// In en, this message translates to:
  /// **'{dbm} dBm'**
  String deviceInfoSignalValue({required int dbm});

  /// No description provided for @deviceInfoNotReported.
  ///
  /// In en, this message translates to:
  /// **'Not reported'**
  String get deviceInfoNotReported;

  /// No description provided for @deviceInfoConfigVersion.
  ///
  /// In en, this message translates to:
  /// **'Applied config version'**
  String get deviceInfoConfigVersion;

  /// No description provided for @deviceInfoConfigHash.
  ///
  /// In en, this message translates to:
  /// **'Applied config hash'**
  String get deviceInfoConfigHash;

  /// No description provided for @deviceInfoLatestConfigVersion.
  ///
  /// In en, this message translates to:
  /// **'Latest config version'**
  String get deviceInfoLatestConfigVersion;

  /// No description provided for @deviceInfoConfigApplied.
  ///
  /// In en, this message translates to:
  /// **'Applied'**
  String get deviceInfoConfigApplied;

  /// No description provided for @deviceInfoConfigPending.
  ///
  /// In en, this message translates to:
  /// **'Waiting for device'**
  String get deviceInfoConfigPending;

  /// No description provided for @deviceInfoReadOnlyNote.
  ///
  /// In en, this message translates to:
  /// **'This information is read-only in this release.'**
  String get deviceInfoReadOnlyNote;

  /// No description provided for @deviceInfoNoDevice.
  ///
  /// In en, this message translates to:
  /// **'No device information is available yet.'**
  String get deviceInfoNoDevice;

  /// No description provided for @automationsTitle.
  ///
  /// In en, this message translates to:
  /// **'Automations'**
  String get automationsTitle;

  /// No description provided for @automationsNote.
  ///
  /// In en, this message translates to:
  /// **'Editing is coming in the pilot release. The device is running these rules locally.'**
  String get automationsNote;

  /// No description provided for @automationsIrrigationTitle.
  ///
  /// In en, this message translates to:
  /// **'Irrigation'**
  String get automationsIrrigationTitle;

  /// No description provided for @automationsIrrigationExplain.
  ///
  /// In en, this message translates to:
  /// **'Zones water automatically when soil moisture drops below the start level and stop at the stop level.'**
  String get automationsIrrigationExplain;

  /// No description provided for @automationsMistTitle.
  ///
  /// In en, this message translates to:
  /// **'Mist'**
  String get automationsMistTitle;

  /// No description provided for @automationsMistExplain.
  ///
  /// In en, this message translates to:
  /// **'Mist runs when air humidity is low. It pauses if the air sensor fails.'**
  String get automationsMistExplain;

  /// No description provided for @automationsAquaponicsTitle.
  ///
  /// In en, this message translates to:
  /// **'Aquaponics'**
  String get automationsAquaponicsTitle;

  /// No description provided for @automationsAquaponicsExplain.
  ///
  /// In en, this message translates to:
  /// **'The return pump and aerator keep the fish loop running. The aerator is wired to stay on if power or control fails.'**
  String get automationsAquaponicsExplain;

  /// No description provided for @automationsTankTempTitle.
  ///
  /// In en, this message translates to:
  /// **'Fish tank temperature'**
  String get automationsTankTempTitle;

  /// No description provided for @automationsTankTempExplain.
  ///
  /// In en, this message translates to:
  /// **'Temperature is monitored for warnings only. There is no automatic heating or cooling.'**
  String get automationsTankTempExplain;

  /// No description provided for @automationsSamplingTitle.
  ///
  /// In en, this message translates to:
  /// **'Sampling'**
  String get automationsSamplingTitle;

  /// No description provided for @automationsSamplingExplain.
  ///
  /// In en, this message translates to:
  /// **'How often the controller reads sensors and publishes its state.'**
  String get automationsSamplingExplain;

  /// No description provided for @automationsSafetyTitle.
  ///
  /// In en, this message translates to:
  /// **'Safety'**
  String get automationsSafetyTitle;

  /// No description provided for @automationsSafetyExplain.
  ///
  /// In en, this message translates to:
  /// **'Safety limits applied on the controller before any command runs.'**
  String get automationsSafetyExplain;

  /// No description provided for @automationsManualMax.
  ///
  /// In en, this message translates to:
  /// **'Manual run maximum: {seconds} s'**
  String automationsManualMax({required int seconds});

  /// No description provided for @automationsZoneRule.
  ///
  /// In en, this message translates to:
  /// **'Zone {zone}: water below {onBelow}%, stop at {offAbove}%'**
  String automationsZoneRule({
    required int zone,
    required int onBelow,
    required int offAbove,
  });

  /// No description provided for @automationsLimits.
  ///
  /// In en, this message translates to:
  /// **'Max {maxRunS} s per run · cooldown {cooldownS} s · daily limit {dailyS} s'**
  String automationsLimits({
    required int maxRunS,
    required int cooldownS,
    required int dailyS,
  });

  /// No description provided for @automationsCalibration.
  ///
  /// In en, this message translates to:
  /// **'Calibration: dry {dry} · wet {wet} (raw)'**
  String automationsCalibration({required int dry, required int wet});

  /// No description provided for @automationsMistRule.
  ///
  /// In en, this message translates to:
  /// **'Mist when humidity is below {onBelow}% and stop above {offAbove}%'**
  String automationsMistRule({required int onBelow, required int offAbove});

  /// No description provided for @automationsMistManualMax.
  ///
  /// In en, this message translates to:
  /// **'Manual mist maximum: {seconds} s'**
  String automationsMistManualMax({required int seconds});

  /// No description provided for @automationsReturnPumpModeOn.
  ///
  /// In en, this message translates to:
  /// **'Return pump: always on, protected by the sump float'**
  String get automationsReturnPumpModeOn;

  /// No description provided for @automationsAeratorPauseMax.
  ///
  /// In en, this message translates to:
  /// **'Aerator pause maximum: {seconds} s (maintenance only)'**
  String automationsAeratorPauseMax({required int seconds});

  /// No description provided for @automationsReturnPauseMax.
  ///
  /// In en, this message translates to:
  /// **'Return pump pause maximum: {seconds} s (maintenance only)'**
  String automationsReturnPauseMax({required int seconds});

  /// No description provided for @automationsTankTempRange.
  ///
  /// In en, this message translates to:
  /// **'Safe band: {min}–{max} °C'**
  String automationsTankTempRange({required String min, required String max});

  /// No description provided for @automationsTankTempOffset.
  ///
  /// In en, this message translates to:
  /// **'Sensor offset: {offset} °C'**
  String automationsTankTempOffset({required String offset});

  /// No description provided for @automationsSamplingSensors.
  ///
  /// In en, this message translates to:
  /// **'Sensors every {ms} ms'**
  String automationsSamplingSensors({required int ms});

  /// No description provided for @automationsSamplingTemp.
  ///
  /// In en, this message translates to:
  /// **'Tank temperature every {ms} ms'**
  String automationsSamplingTemp({required int ms});

  /// No description provided for @automationsSamplingPublish.
  ///
  /// In en, this message translates to:
  /// **'State published every {s} s'**
  String automationsSamplingPublish({required int s});

  /// No description provided for @automationsSamplingRetain.
  ///
  /// In en, this message translates to:
  /// **'Retained state every {s} s'**
  String automationsSamplingRetain({required int s});

  /// No description provided for @automationsSafetyTtl.
  ///
  /// In en, this message translates to:
  /// **'Commands expire after {s} s'**
  String automationsSafetyTtl({required int s});

  /// No description provided for @automationsSafetyFloat.
  ///
  /// In en, this message translates to:
  /// **'Low-water debounce: {ms} ms'**
  String automationsSafetyFloat({required int ms});

  /// No description provided for @automationsSafetyEstop.
  ///
  /// In en, this message translates to:
  /// **'Emergency-stop debounce: {ms} ms'**
  String automationsSafetyEstop({required int ms});

  /// No description provided for @automationsUnavailable.
  ///
  /// In en, this message translates to:
  /// **'Automation settings are not available yet.'**
  String get automationsUnavailable;

  /// No description provided for @languageTitle.
  ///
  /// In en, this message translates to:
  /// **'Language'**
  String get languageTitle;

  /// No description provided for @languageHelper.
  ///
  /// In en, this message translates to:
  /// **'More languages coming later.'**
  String get languageHelper;

  /// No description provided for @languageChanged.
  ///
  /// In en, this message translates to:
  /// **'Language changed to {language}'**
  String languageChanged({required String language});

  /// No description provided for @helpTitle.
  ///
  /// In en, this message translates to:
  /// **'Help & safety'**
  String get helpTitle;

  /// No description provided for @helpRainTitle.
  ///
  /// In en, this message translates to:
  /// **'Rainwater is not fish-ready'**
  String get helpRainTitle;

  /// No description provided for @helpRainBody.
  ///
  /// In en, this message translates to:
  /// **'Rainwater is collected from the roof and stored in the rain tank. Test it before any use with fish. The app never tops up the fish tank automatically.'**
  String get helpRainBody;

  /// No description provided for @helpModelFishTitle.
  ///
  /// In en, this message translates to:
  /// **'Model fish only'**
  String get helpModelFishTitle;

  /// No description provided for @helpModelFishBody.
  ///
  /// In en, this message translates to:
  /// **'This farm is set up for model fish. Do not add live fish until aeration monitoring, backup power and a redesigned emergency stop are in place.'**
  String get helpModelFishBody;

  /// No description provided for @helpEstimatedTitle.
  ///
  /// In en, this message translates to:
  /// **'Estimated water use'**
  String get helpEstimatedTitle;

  /// No description provided for @helpEstimatedBody.
  ///
  /// In en, this message translates to:
  /// **'Water use is estimated from pump run time × measured flow rate (L/min). It is not a flow-meter measurement.'**
  String get helpEstimatedBody;

  /// No description provided for @helpEstopTitle.
  ///
  /// In en, this message translates to:
  /// **'Emergency stop and power loss'**
  String get helpEstopTitle;

  /// No description provided for @helpEstopBody.
  ///
  /// In en, this message translates to:
  /// **'The emergency stop cuts pumps, mist and the return pump. The aerator stays powered. If the controller loses power or connection, it keeps its own safety rules and automation locally.'**
  String get helpEstopBody;

  /// No description provided for @helpOfflineTitle.
  ///
  /// In en, this message translates to:
  /// **'When you\'re offline'**
  String get helpOfflineTitle;

  /// No description provided for @helpOfflineBody.
  ///
  /// In en, this message translates to:
  /// **'You can view the last saved data, but pump controls and saving water tests need a connection. Commands are never queued for later.'**
  String get helpOfflineBody;

  /// No description provided for @helpIrrigationTitle.
  ///
  /// In en, this message translates to:
  /// **'How automatic watering works'**
  String get helpIrrigationTitle;

  /// No description provided for @helpIrrigationBody.
  ///
  /// In en, this message translates to:
  /// **'The controller waters a zone when soil moisture falls below the start level and stops at the stop level. Low rain water, an engaged emergency stop or a control fault blocks irrigation.'**
  String get helpIrrigationBody;

  /// No description provided for @aboutTitle.
  ///
  /// In en, this message translates to:
  /// **'About Farm Loop'**
  String get aboutTitle;

  /// No description provided for @aboutDescription.
  ///
  /// In en, this message translates to:
  /// **'Farm Loop helps you watch water, soil and fish on your farm, and water only when it is needed.'**
  String get aboutDescription;

  /// No description provided for @aboutVersionLabel.
  ///
  /// In en, this message translates to:
  /// **'Version'**
  String get aboutVersionLabel;

  /// No description provided for @aboutEnvironmentLabel.
  ///
  /// In en, this message translates to:
  /// **'Environment'**
  String get aboutEnvironmentLabel;

  /// No description provided for @aboutH0Note.
  ///
  /// In en, this message translates to:
  /// **'This is the H0 24-hour vertical slice — a demo build, not the full commercial product.'**
  String get aboutH0Note;

  /// No description provided for @aboutFontsNote.
  ///
  /// In en, this message translates to:
  /// **'Fonts: Manrope, Inter, Noto Sans Devanagari and Noto Sans Telugu (SIL Open Font License).'**
  String get aboutFontsNote;
}

class _AppLocalizationsDelegate
    extends LocalizationsDelegate<AppLocalizations> {
  const _AppLocalizationsDelegate();

  @override
  Future<AppLocalizations> load(Locale locale) {
    return SynchronousFuture<AppLocalizations>(lookupAppLocalizations(locale));
  }

  @override
  bool isSupported(Locale locale) =>
      <String>['en', 'hi', 'te'].contains(locale.languageCode);

  @override
  bool shouldReload(_AppLocalizationsDelegate old) => false;
}

AppLocalizations lookupAppLocalizations(Locale locale) {
  // Lookup logic when only language code is specified.
  switch (locale.languageCode) {
    case 'en':
      return AppLocalizationsEn();
    case 'hi':
      return AppLocalizationsHi();
    case 'te':
      return AppLocalizationsTe();
  }

  throw FlutterError(
    'AppLocalizations.delegate failed to load unsupported locale "$locale". This is likely '
    'an issue with the localizations generation tool. Please file an issue '
    'on GitHub with a reproducible sample app and the gen-l10n configuration '
    'that was used.',
  );
}
