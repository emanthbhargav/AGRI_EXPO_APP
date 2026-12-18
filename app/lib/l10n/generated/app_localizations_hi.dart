// ignore: unused_import
import 'package:intl/intl.dart' as intl;

import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for Hindi (`hi`).
class AppLocalizationsHi extends AppLocalizations {
  AppLocalizationsHi([String locale = 'hi']) : super(locale);

  @override
  String get appName => 'Farm Loop';

  @override
  String get tagline => 'अपना पानी देखें। कम में उगाएँ।';

  @override
  String versionFooter({required String version, required String build}) {
    return 'v$version ($build)';
  }

  @override
  String get demoBuildFooter => 'डेमो बिल्ड';

  @override
  String get languageButton => 'English · हिन्दी · తెలుగు';

  @override
  String get languageEnglish => 'English';

  @override
  String get languageHindi => 'हिन्दी';

  @override
  String get languageTelugu => 'తెలుగు';

  @override
  String get actionRetry => 'पुनः प्रयास करें';

  @override
  String get actionCancel => 'रद्द करें';

  @override
  String get actionBack => 'वापस';

  @override
  String get actionClose => 'बंद करें';

  @override
  String get actionView => 'देखें';

  @override
  String get actionSeeAll => 'सभी देखें';

  @override
  String get actionSignOut => 'साइन आउट करें';

  @override
  String get actionOk => 'ठीक है';

  @override
  String get actionRefresh => 'रीफ़्रेश करें';

  @override
  String get actionSave => 'सहेजें';

  @override
  String get loadingLabel => 'लोड हो रहा है…';

  @override
  String get placeholderComingSoon => 'जल्द आ रहा है';

  @override
  String get placeholderBody =>
      'यह स्क्रीन इस डेमो बिल्ड के अगले अपडेट में उपलब्ध होगी।';

  @override
  String get navHome => 'होम';

  @override
  String get navZones => 'ज़ोन';

  @override
  String get navWater => 'पानी';

  @override
  String get navInsights => 'इनसाइट्स';

  @override
  String get navMore => 'अधिक';

  @override
  String get chipLive => 'लाइव';

  @override
  String get chipDemo => 'डेमो';

  @override
  String get chipOffline => 'ऑफ़लाइन';

  @override
  String get modeAuto => 'ऑटो';

  @override
  String get modeManual => 'मैनुअल';

  @override
  String get modeMaintenance => 'रखरखाव';

  @override
  String get timeJustNow => 'अभी-अभी';

  @override
  String timeSecondsAgo({required int count}) {
    return '$count सेकंड पहले';
  }

  @override
  String timeMinutesAgo({required int count}) {
    return '$count मिनट पहले';
  }

  @override
  String timeHoursAgo({required int count}) {
    return '$count घंटे पहले';
  }

  @override
  String timeDaysAgo({required int count}) {
    return '$count दिन पहले';
  }

  @override
  String get timeUnknown => 'समय अज्ञात';

  @override
  String lastUpdatedLabel({required String age}) {
    return 'अंतिम अपडेट $age';
  }

  @override
  String sourceLabel({required String source}) {
    return 'स्रोत: $source';
  }

  @override
  String get sourceDevice => 'डिवाइस';

  @override
  String get sourceSimulator => 'सिम्युलेटर (डेमो)';

  @override
  String get sourceSeed => 'सीड किया गया डेमो डेटा';

  @override
  String get sourceWorker => 'बैकएंड';

  @override
  String get sourceRpc => 'पानी परीक्षण जाँच';

  @override
  String get signInEmailLabel => 'ईमेल';

  @override
  String get signInEmailHint => 'farmer@example.com';

  @override
  String get signInPasswordLabel => 'पासवर्ड';

  @override
  String get signInShowPassword => 'पासवर्ड दिखाएँ';

  @override
  String get signInHidePassword => 'पासवर्ड छिपाएँ';

  @override
  String get signInButton => 'साइन इन करें';

  @override
  String get signInSigningIn => 'साइन इन हो रहा है…';

  @override
  String get signInDemoButton => '???? ?? ??? ??? ???? ?? ????';

  @override
  String get signInEmailRequired => 'अपना ईमेल पता दर्ज करें।';

  @override
  String get signInEmailInvalid => 'मान्य ईमेल पता दर्ज करें।';

  @override
  String get signInPasswordRequired => 'अपना पासवर्ड दर्ज करें।';

  @override
  String get signInInvalidCredentialsTitle => 'साइन इन नहीं हो सका';

  @override
  String get signInInvalidCredentialsBody => 'ईमेल या पासवर्ड गलत है।';

  @override
  String get signInNetworkTitle => 'Farm Loop से संपर्क नहीं हो सका';

  @override
  String get signInNetworkBody => 'अपना कनेक्शन जाँचें और फिर कोशिश करें।';

  @override
  String get signInLanguageSheetTitle => 'भाषा';

  @override
  String get configErrorTitle => 'ऐप कॉन्फ़िगर नहीं है';

  @override
  String configErrorBody({required String missing}) {
    return 'इस बिल्ड में आवश्यक सेटिंग्स नहीं हैं: $missing।';
  }

  @override
  String get configErrorHint =>
      'SUPABASE_URL, SUPABASE_ANON_KEY और SITE_ID के लिए --dart-define के साथ फिर से बिल्ड करें।';

  @override
  String get demoRibbonSimulated => 'डेमो — सिम्युलेटेड डिवाइस';

  @override
  String get demoRibbonSeeded => 'डेमो — सीड किया गया डेटा';

  @override
  String offlineBanner({required String age}) {
    return 'ऑफ़लाइन — अंतिम अपडेट $age';
  }

  @override
  String get offlineBannerNoData => 'ऑफ़लाइन — अभी कोई सहेजा डेटा नहीं';

  @override
  String staleBanner({required String age}) {
    return 'अंतिम अपडेट $age — रीडिंग पुरानी हो सकती है';
  }

  @override
  String get offlineHelper =>
      'आप ऑफ़लाइन हैं। आप अंतिम अपडेट देख सकते हैं, लेकिन पंप नियंत्रण के लिए कनेक्शन ज़रूरी है।';

  @override
  String get offlineNoCacheTitle => 'अभी कोई सहेजा डेटा नहीं';

  @override
  String get offlineNoCacheBody =>
      'पहली बार अपना फ़ार्म लोड करने के लिए इंटरनेट से कनेक्ट करें।';

  @override
  String get refreshFailed =>
      'रीफ़्रेश नहीं हो सका। अंतिम सहेजा डेटा दिखाया जा रहा है।';

  @override
  String get reconnecting => 'फिर से कनेक्ट हो रहा है…';

  @override
  String get alertsTitle => 'अलर्ट';

  @override
  String get alertsBellTooltip => 'अलर्ट';

  @override
  String get alertsBellSemanticsNone => 'अलर्ट, कोई खुला नहीं';

  @override
  String alertsBellSemantics({required int count}) {
    return 'अलर्ट, $count खुले';
  }

  @override
  String get homeLoopTitle => 'आपका फ़ार्म लूप';

  @override
  String get loopWaterTitle => 'पानी';

  @override
  String get loopFishTitle => 'मछली';

  @override
  String get loopWasteTitle => 'अपशिष्ट';

  @override
  String get loopWaterOk => 'टैंक ठीक';

  @override
  String get loopWaterLow => 'टैंक कम';

  @override
  String get loopUnavailable => 'उपलब्ध नहीं';

  @override
  String loopFishOk({required String temp}) {
    return '$temp °C · मॉडल मछली';
  }

  @override
  String loopFishTooWarm({required String temp}) {
    return '$temp °C · बहुत गर्म';
  }

  @override
  String loopFishTooCool({required String temp}) {
    return '$temp °C · बहुत ठंडा';
  }

  @override
  String get loopWasteOk => 'खाद बन रही है';

  @override
  String loopStripSemantics({required String title, required String status}) {
    return '$title: $status';
  }

  @override
  String get homeAlertsAllClear => 'सब ठीक है';

  @override
  String get homeWarningsOne => '1 चेतावनी';

  @override
  String homeWarningsCount({required int count}) {
    return '$count चेतावनियाँ';
  }

  @override
  String get homeWaterTodayTitle => 'आज इस्तेमाल हुआ पानी';

  @override
  String get estimatedLabel => 'अनुमानित';

  @override
  String get homePumpTime => 'पंप समय';

  @override
  String get homeWaterNotCalibrated => 'कैलिब्रेट नहीं';

  @override
  String get homeWaterMethodNote =>
      'अनुमानित पानी = पंप चलने का समय × मापा गया प्रवाह दर।';

  @override
  String pumpTimeValue({required int minutes, required int seconds}) {
    return '$minutes मिनट $seconds सेकंड';
  }

  @override
  String pumpTimeHoursMinutes({required int hours, required int minutes}) {
    return '$hours घंटे $minutes मिनट';
  }

  @override
  String litresValue({required String litres}) {
    return '$litres L';
  }

  @override
  String get homeZonesTitle => 'ज़ोन';

  @override
  String get homeQuickActionsTitle => 'त्वरित क्रियाएँ';

  @override
  String get quickActionWaterZone => 'ज़ोन में पानी दें';

  @override
  String get quickActionLogWaterTest => 'पानी परीक्षण दर्ज करें';

  @override
  String get quickActionViewTrial => 'ट्रायल देखें';

  @override
  String get homeEmptyTitle => 'अभी कोई फ़ार्म डेटा नहीं';

  @override
  String get homeEmptyBody =>
      'इंटरनेट से कनेक्ट करें और रीफ़्रेश के लिए नीचे खींचें।';

  @override
  String get homeErrorTitle => 'फ़ार्म डेटा लोड नहीं हो सका';

  @override
  String get zonesTitle => 'ज़ोन';

  @override
  String get zonesHelper =>
      'मिट्टी की नमी प्रत्येक प्रोब के सूखे/गीले कैलिब्रेशन से एक सापेक्ष सूचकांक है।';

  @override
  String get zonesPausedBanner => 'सिंचाई रुकी है — बारिश का टैंक कम है।';

  @override
  String zoneName({required int zone}) {
    return 'ज़ोन $zone';
  }

  @override
  String get zoneStatusOk => 'ठीक';

  @override
  String get zoneStatusDry => 'सूखा';

  @override
  String get zoneStatusWatering => 'पानी दिया जा रहा है';

  @override
  String get zoneStatusBlocked => 'अवरुद्ध';

  @override
  String get zoneStatusSensorUnavailable => 'सेंसर उपलब्ध नहीं';

  @override
  String get zoneBlockedRainLow => 'अवरुद्ध — बारिश का टैंक कम';

  @override
  String get zoneBlockedEstop => 'अवरुद्ध — आपातकालीन स्टॉप चालू';

  @override
  String get zoneBlockedExpander => 'अवरुद्ध — नियंत्रण एक्सपैंडर खराबी';

  @override
  String get zoneBlockedDailyLimit => 'अवरुद्ध — दैनिक सीमा पूरी';

  @override
  String get zoneBlockedGeneric => 'अवरुद्ध';

  @override
  String get zoneMoistureLabel => 'मिट्टी की नमी';

  @override
  String zoneThresholdWaterBelow({required int onBelow}) {
    return 'नीचे $onBelow% पर पानी दें';
  }

  @override
  String zoneThresholdStopAt({required int offAbove}) {
    return '$offAbove% पर रोकें';
  }

  @override
  String zoneThresholdSemantics({
    required int zone,
    required int pct,
    required int onBelow,
    required int offAbove,
  }) {
    return 'ज़ोन $zone मिट्टी की नमी $pct प्रतिशत। $onBelow से नीचे पानी दें, $offAbove पर रोकें।';
  }

  @override
  String zoneSensorRaw({required int raw}) {
    return 'कच्चा मान $raw';
  }

  @override
  String get zoneSensorInvalidHelper =>
      'रीडिंग अमान्य है। इस ज़ोन की स्वचालित सिंचाई रुकी हुई है।';

  @override
  String get zonePumpCardTitle => 'पंप';

  @override
  String get zoneStateLabel => 'स्थिति';

  @override
  String zonePumpRunning({required int remaining}) {
    return 'चल रहा है — $remaining सेकंड शेष';
  }

  @override
  String get zoneWaitingForDevice => 'डिवाइस की प्रतीक्षा…';

  @override
  String get zoneRunTodayLabel => 'आज का रनटाइम';

  @override
  String get zoneEstLitresLabel => 'आज अनुमानित लीटर';

  @override
  String get zoneWaterNow => 'अभी पानी दें';

  @override
  String get zoneStop => 'रोकें';

  @override
  String get zoneStopAll => 'पानी देना रोकें';

  @override
  String get zoneStopRequested => 'रोकने का अनुरोध — डिवाइस की प्रतीक्षा';

  @override
  String get zoneCalibrationTitle => 'मिट्टी कैलिब्रेशन (केवल पढ़ने के लिए)';

  @override
  String get zoneCalibrationDry => 'सूखा कच्चा मान';

  @override
  String get zoneCalibrationWet => 'गीला कच्चा मान';

  @override
  String get zoneIrTitle => 'मोशन सेंसर';

  @override
  String get zoneIrNoMotion => 'कोई गति नहीं';

  @override
  String get zoneIrMotion => 'गति मिली — केवल जानकारी के लिए';

  @override
  String get zoneIrInvalid => 'मोशन सेंसर उपलब्ध नहीं';

  @override
  String get zoneRulesTitle => 'स्वचालित नियम';

  @override
  String zoneRuleOnBelow({required int onBelow}) {
    return 'नमी $onBelow% से नीचे होने पर पानी दें';
  }

  @override
  String zoneRuleOffAbove({required int offAbove}) {
    return '$offAbove% पर रोकें';
  }

  @override
  String zoneRuleMaxRun({required int maxRunS}) {
    return 'अधिकतम रन $maxRunS सेकंड';
  }

  @override
  String zoneRuleCooldown({required int cooldownS}) {
    return 'कूलडाउन $cooldownS सेकंड';
  }

  @override
  String zoneRuleDaily({required int dailyS}) {
    return 'दैनिक सीमा $dailyS सेकंड';
  }

  @override
  String zoneRunSheetTitle({required int zone}) {
    return 'ज़ोन $zone में पानी दें';
  }

  @override
  String zoneRunSheetContext({required int pct, required int onBelow}) {
    return 'मिट्टी की नमी $pct% · ऑटो सीमा: $onBelow% से नीचे पानी';
  }

  @override
  String zoneRunSheetContextNoSensor({required int onBelow}) {
    return 'मिट्टी की नमी उपलब्ध नहीं · ऑटो सीमा: $onBelow% से नीचे पानी';
  }

  @override
  String get runDurationLabel => 'अवधि';

  @override
  String runDurationSeconds({required int seconds}) {
    return '$seconds सेकंड';
  }

  @override
  String runSheetHelper({required int max}) {
    return 'समय समाप्त होने पर पंप अपने आप बंद हो जाएगा। अधिकतम मैनुअल रन $max सेकंड है।';
  }

  @override
  String runSheetStart({required int seconds}) {
    return '$seconds सेकंड के लिए पानी देना शुरू करें';
  }

  @override
  String get runSheetBlockedRainLow =>
      'बारिश का टैंक कम है — पानी देना बंद है।';

  @override
  String get runSheetBlockedEstop =>
      'आपातकालीन स्टॉप चालू है — पानी देना बंद है।';

  @override
  String get runSheetBlockedExpander =>
      'नियंत्रण एक्सपैंडर खराबी — पानी देना बंद है।';

  @override
  String get runSheetBlockedOffline =>
      'आप ऑफ़लाइन हैं — पानी देने के लिए कनेक्शन चाहिए।';

  @override
  String get runSheetBlockedDeviceOffline =>
      'डिवाइस ऑफ़लाइन है — दोबारा कनेक्ट होने तक पानी देना उपलब्ध नहीं।';

  @override
  String get runSheetBlockedMaintenance =>
      'रखरखाव मोड — मैनुअल पानी देना उपलब्ध नहीं।';

  @override
  String get runSheetBlockedModeUnknown =>
      'डिवाइस मोड उपलब्ध नहीं — पानी देना बंद है।';

  @override
  String get runSheetBlockedAlreadyRunning => 'यह ज़ोन पहले से चल रहा है।';

  @override
  String get runSheetBlockedNotPermitted => 'आपको पानी देने की अनुमति नहीं है।';

  @override
  String get runSheetBlockedClock =>
      'कंट्रोलर का समय सिंक नहीं है — पानी देना बंद है।';

  @override
  String get runSheetBlockedDailyLimit => 'दैनिक सीमा पूरी — पानी देना बंद है।';

  @override
  String get runSheetSensorInvalidNote =>
      'मिट्टी सेंसर रीडिंग उपलब्ध नहीं है। मैनुअल पानी देना अभी भी अनुमत है — आँख से देखकर पानी दें।';

  @override
  String get commandSending => 'भेजा जा रहा है…';

  @override
  String get commandCompleted => 'पूरा हुआ';

  @override
  String get commandRejectedTitle => 'पंप शुरू नहीं हुआ';

  @override
  String get commandFailedTitle => 'कार्रवाई विफल';

  @override
  String get commandTimedOut => 'समय समाप्त — डिवाइस जाँचें';

  @override
  String get commandPumpNotStartedRainLow =>
      'पंप शुरू नहीं हुआ: बारिश का टैंक कम है।';

  @override
  String commandRejectedReason({required String reason}) {
    return 'पंप शुरू नहीं हुआ: $reason।';
  }

  @override
  String get commandStopped => 'रोक दिया';

  @override
  String commandModePending({required String mode}) {
    return '$mode पर स्विच हो रहा है…';
  }

  @override
  String commandModeChanged({required String mode}) {
    return 'मोड $mode हो गया';
  }

  @override
  String get commandGenericFailure => 'कार्रवाई पूरी नहीं हुई। फिर कोशिश करें।';

  @override
  String get reasonLowRainWater => 'बारिश का टैंक कम है';

  @override
  String get reasonSumpLow => 'सम्प कम है';

  @override
  String get reasonEstop => 'आपातकालीन स्टॉप चालू है';

  @override
  String get reasonExpanderFault => 'नियंत्रण एक्सपैंडर खराबी';

  @override
  String get reasonDhtInvalid => 'हवा सेंसर उपलब्ध नहीं';

  @override
  String get reasonSensorInvalid => 'मिट्टी सेंसर उपलब्ध नहीं';

  @override
  String get reasonDeviceOffline => 'डिवाइस ऑफ़लाइन है';

  @override
  String get reasonCommandExpired => 'कमांड समय-समाप्त';

  @override
  String get reasonClockUnsynced => 'समय सिंक नहीं है';

  @override
  String get reasonAlreadyRunning => 'पहले से चल रहा है';

  @override
  String get reasonModeNotAllowed => 'इस मोड में अनुमत नहीं';

  @override
  String get reasonDurationExceedsLimit => 'मैनुअल रन के लिए बहुत लंबा';

  @override
  String get reasonInvalidParams => 'अमान्य अनुरोध';

  @override
  String get reasonCompletionTimeout => 'डिवाइस ने पूर्णता की पुष्टि नहीं की';

  @override
  String get reasonLivestockProtected => 'लाइव स्टॉक कॉन्फ़िगर होने पर बंद';

  @override
  String get reasonDailyLimit => 'दैनिक सीमा पूरी';

  @override
  String get reasonCooldown => 'कूलडाउन चल रहा है';

  @override
  String get reasonGeneric => 'कुछ गलत हो गया';

  @override
  String get errOfflineTitle => 'आप ऑफ़लाइन हैं';

  @override
  String get errOfflineBody =>
      'अपना कनेक्शन जाँचें और फिर कोशिश करें। सहेजा डेटा अभी भी उपलब्ध है।';

  @override
  String get errUnauthenticatedTitle => 'सत्र समाप्त हो गया';

  @override
  String get errUnauthenticatedBody => 'जारी रखने के लिए फिर से साइन इन करें।';

  @override
  String get errForbiddenTitle => 'अनुमति नहीं';

  @override
  String get errForbiddenBody => 'इस कार्रवाई की आपको अनुमति नहीं है।';

  @override
  String get errNotFoundTitle => 'उपलब्ध नहीं';

  @override
  String get errNotFoundBody =>
      'यह रिकॉर्ड अब उपलब्ध नहीं है। रीफ़्रेश करके फिर कोशिश करें।';

  @override
  String get errConflictTitle => 'कुछ बदल गया';

  @override
  String get errConflictBody =>
      'आपकी कार्रवाई पूरी होने से पहले डेटा बदल गया। रीफ़्रेश करके फिर कोशिश करें।';

  @override
  String get errValidationTitle => 'विवरण जाँचें';

  @override
  String get errValidationBody =>
      'कुछ मान मान्य नहीं हैं। फ़ॉर्म जाँचें और फिर कोशिश करें।';

  @override
  String get errWaterTestRangeTitle => 'मान सीमा से बाहर';

  @override
  String get errWaterTestRangeBody =>
      'परीक्षण मान जाँचें: pH 0–14, अमोनिया 0–8 ppm, नाइट्राइट 0–5 ppm।';

  @override
  String get errDeviceOfflineTitle => 'डिवाइस ऑफ़लाइन है';

  @override
  String get errDeviceOfflineBody =>
      'डिवाइस ऑफ़लाइन है। दोबारा कनेक्ट होने तक नियंत्रण उपलब्ध नहीं।';

  @override
  String get errLivestockProtectedTitle => 'लाइव स्टॉक के लिए बंद';

  @override
  String get errLivestockProtectedBody =>
      'लाइव स्टॉक कॉन्फ़िगर होने पर यह कार्रवाई बंद है।';

  @override
  String get errCommandExpiredTitle => 'कमांड समय-समाप्त';

  @override
  String get errCommandExpiredBody =>
      'डिवाइस को समय पर अनुरोध नहीं मिला। कनेक्शन जाँचें और फिर कोशिश करें।';

  @override
  String get errRateLimitedTitle => 'बहुत अधिक अनुरोध';

  @override
  String get errRateLimitedBody => 'थोड़ी देर रुकें और फिर कोशिश करें।';

  @override
  String get errInternalTitle => 'कुछ गलत हो गया';

  @override
  String errInternalBody({required String code}) {
    return 'फिर कोशिश करें। बार-बार ऐसा हो तो कोड $code के साथ सहायता से संपर्क करें।';
  }

  @override
  String get errEmailNotConfirmedTitle => 'ईमेल की पुष्टि नहीं हुई';

  @override
  String get errEmailNotConfirmedBody =>
      'इस खाते का ईमेल अभी पुष्ट नहीं है। सहायता के लिए अपने फ़ार्म प्रशासक से संपर्क करें।';

  @override
  String errDurationBody({required int max}) {
    return 'मैनुअल पानी देना $max सेकंड तक सीमित है।';
  }

  @override
  String get errModeNotAllowedBody =>
      'डिवाइस के वर्तमान मोड में यह कार्रवाई अनुमत नहीं है।';

  @override
  String get errAlreadyRunningBody => 'यह ज़ोन या एक्चुएटर पहले से चल रहा है।';

  @override
  String get errClockBody =>
      'कंट्रोलर को समय मिलने तक निर्धारित सिंचाई रुकी रहेगी।';

  @override
  String get errReasonGenericBody =>
      'फिर कोशिश करें। बार-बार ऐसा हो तो डिवाइस से कनेक्शन जाँचें।';

  @override
  String get errUnknownTitle => 'कुछ गलत हो गया';

  @override
  String get errUnknownBody => 'कृपया फिर कोशिश करें।';

  @override
  String supportCodeLabel({required String code}) {
    return 'सहायता कोड: $code';
  }

  @override
  String get alertsFilterAll => 'सभी';

  @override
  String get alertsFilterOpen => 'खुले';

  @override
  String get alertsFilterCritical => 'गंभीर';

  @override
  String get alertsFilterWarning => 'चेतावनी';

  @override
  String get alertsFilterResolved => 'सुलझे';

  @override
  String get alertsEmptyTitle => 'कोई अलर्ट नहीं';

  @override
  String get alertsEmptyBody => 'आपका फ़ार्म स्थिर है। नए अलर्ट यहाँ दिखेंगे।';

  @override
  String get alertStatusOpen => 'खुला';

  @override
  String get alertStatusAcknowledged => 'स्वीकृत';

  @override
  String get alertStatusResolved => 'सुलझा';

  @override
  String get alertSeverityCritical => 'गंभीर';

  @override
  String get alertSeverityWarning => 'चेतावनी';

  @override
  String get alertSeverityInfo => 'जानकारी';

  @override
  String get alertDetailTitle => 'अलर्ट विवरण';

  @override
  String alertOpenedAt({required String time}) {
    return '$time खुला';
  }

  @override
  String alertResolvedAt({required String time}) {
    return '$time सुलझा';
  }

  @override
  String get alertAcknowledgedByYou =>
      'आपने स्वीकार किया · स्थिति ठीक होने की प्रतीक्षा';

  @override
  String get alertAcknowledgeButton => 'स्वीकार करें';

  @override
  String get alertAcknowledgedToast => 'अलर्ट स्वीकार किया गया';

  @override
  String get alertWhatHappened => 'क्या हुआ';

  @override
  String get alertWhatSystemDid => 'सिस्टम ने क्या किया';

  @override
  String get alertWhatToDo => 'क्या करें';

  @override
  String get alertContextTitle => 'विवरण';

  @override
  String alertContextZone({required int zone}) {
    return 'ज़ोन $zone';
  }

  @override
  String alertContextValue({required String value}) {
    return 'मापा गया मान: $value';
  }

  @override
  String alertContextRange({required String min, required String max}) {
    return 'अपेक्षित सीमा: $min–$max';
  }

  @override
  String alertContextLimit({required String max}) {
    return 'सीमा: $max';
  }

  @override
  String get alertCheckPowerWifi =>
      'कंट्रोल बॉक्स पर बिजली और वाई-फ़ाई जाँचें।';

  @override
  String get alertViewWaterTest => 'पानी परीक्षण देखें';

  @override
  String get alertViewAlert => 'अलर्ट देखें';

  @override
  String get alertGuidanceOnly =>
      'केवल मार्गदर्शन — अपने स्थानीय विस्तार या टेस्ट-किट निर्देशों का पालन करें।';

  @override
  String alertMoreAlerts({required int count}) {
    return '+$count और';
  }

  @override
  String get alertLowRainWaterTitle => 'बारिश का टैंक कम है';

  @override
  String get alertLowRainWaterBody =>
      'पंप की सुरक्षा के लिए सिंचाई रोक दी गई है। बारिश का टैंक भरें।';

  @override
  String get alertLowRainWaterSystemDid =>
      'सारी सिंचाई रोक दी गई और टैंक भरने तक नए पानी देने के अनुरोध अस्वीकार किए जाएँगे।';

  @override
  String get alertLowRainWaterWhatToDo =>
      'बारिश का टैंक भरें। फ़्लोट 5 सेकंड तक OK दिखाने पर सिंचाई फिर शुरू होगी।';

  @override
  String get alertSumpLowTitle => 'सम्प कम है';

  @override
  String get alertSumpLowBody =>
      'रिटर्न पंप की सुरक्षा के लिए उसे रोक दिया गया है। एक्वापोनिक्स सम्प का जल स्तर जाँचें।';

  @override
  String get alertSumpLowSystemDid =>
      'रिटर्न पंप को सूखा चलने से बचाने के लिए रोक दिया गया।';

  @override
  String get alertSumpLowWhatToDo =>
      'एक्वापोनिक्स सम्प का जल स्तर जाँचें। फ़्लोट 5 सेकंड तक OK दिखाने पर रिटर्न पंप फिर शुरू होगा।';

  @override
  String get alertEstopTitle => 'आपातकालीन स्टॉप चालू है';

  @override
  String get alertEstopBody =>
      'पंप और मिस्ट मेकर बंद हैं। एरेटर चालू है। फिर से शुरू करने से पहले स्टॉप छोड़ें और सिस्टम जाँचें।';

  @override
  String get alertEstopSystemDid =>
      'पंप, मिस्ट और रिटर्न पंप बंद हैं। एरेटर चालू रहता है।';

  @override
  String get alertEstopWhatToDo =>
      'आपातकालीन स्टॉप छोड़ें और फिर से शुरू करने से पहले सिस्टम जाँचें।';

  @override
  String get alertDeviceOfflineTitle => 'डिवाइस ऑफ़लाइन है';

  @override
  String get alertDeviceOfflineBody =>
      'कंट्रोल बॉक्स पर बिजली और वाई-फ़ाई जाँचें। दोबारा कनेक्ट होने तक लाइव नियंत्रण उपलब्ध नहीं हैं।';

  @override
  String get alertDeviceOfflineSystemDid =>
      'कंट्रोलर के दोबारा कनेक्ट होने तक लाइव नियंत्रण बंद हैं।';

  @override
  String get alertDeviceOfflineWhatToDo =>
      'कंट्रोल बॉक्स पर बिजली और वाई-फ़ाई जाँचें।';

  @override
  String get alertSoilSensorFaultTitle => 'मिट्टी सेंसर उपलब्ध नहीं';

  @override
  String alertSoilSensorFaultBody({required int zone}) {
    return 'ज़ोन $zone की नमी रीडिंग अमान्य है। इस ज़ोन की स्वचालित सिंचाई रुकी हुई है।';
  }

  @override
  String get alertSoilSensorFaultBodyAny =>
      'एक या अधिक ज़ोन की नमी रीडिंग अमान्य हैं। उन ज़ोन की स्वचालित सिंचाई रुकी हुई है।';

  @override
  String get alertSoilSensorFaultSystemDid =>
      'प्रभावित ज़ोन की स्वचालित सिंचाई रुकी है। मैनुअल पानी देना अभी भी अनुमत है।';

  @override
  String get alertSoilSensorFaultWhatToDo =>
      'मिट्टी प्रोब का कनेक्शन जाँचें। सेंसर फिर मान्य होने पर रीडिंग बहाल हो जाएगी।';

  @override
  String get alertDhtFaultTitle => 'हवा सेंसर उपलब्ध नहीं';

  @override
  String get alertDhtFaultBody =>
      'हवा का तापमान और नमी नहीं पढ़े जा सकते, इसलिए मिस्ट स्वचालन रुका है।';

  @override
  String get alertDhtFaultSystemDid => 'मिस्ट स्वचालन रुका हुआ है।';

  @override
  String get alertDhtFaultWhatToDo =>
      'कंट्रोल बॉक्स में हवा सेंसर का कनेक्शन जाँचें।';

  @override
  String get alertTankTempHighTitle => 'मछली टैंक बहुत गर्म है';

  @override
  String alertTankTempHighBody({required String value, required String max}) {
    return 'टैंक $value °C है — आपकी $max °C सीमा से ऊपर। छाया और एरेशन जाँचें।';
  }

  @override
  String get alertTankTempLowTitle => 'मछली टैंक बहुत ठंडा है';

  @override
  String alertTankTempLowBody({required String value, required String min}) {
    return 'टैंक $value °C है — आपकी $min °C सीमा से नीचे। अपनी मछलियों की सीमा जाँचें।';
  }

  @override
  String get alertTankTempSystemDid =>
      'चेतावनी दी गई। कोई स्वचालित हीटिंग या कूलिंग नहीं है।';

  @override
  String get alertTankTempWhatToDo =>
      'छाया, एरेशन और अपनी मछलियों के लिए सुरक्षित तापमान सीमा जाँचें।';

  @override
  String get alertTankTempSensorFaultTitle => 'मछली टैंक सेंसर उपलब्ध नहीं';

  @override
  String get alertTankTempSensorFaultBody =>
      'टैंक का तापमान नहीं पढ़ा जा सकता। तापमान चेतावनियाँ रुकी हुई हैं।';

  @override
  String get alertTankTempSensorFaultSystemDid =>
      'तापमान चेतावनियाँ रुकी हुई हैं।';

  @override
  String get alertTankTempSensorFaultWhatToDo =>
      'टैंक तापमान सेंसर का कनेक्शन जाँचें।';

  @override
  String get alertIoExpanderFaultTitle => 'नियंत्रण एक्सपैंडर खराबी';

  @override
  String get alertIoExpanderFaultBody =>
      'रिटर्न पंप नियंत्रण उपलब्ध नहीं है। एरेटर फ़ेल-सेफ़ रूप से चालू रहता है। कंट्रोल बॉक्स की वायरिंग जाँचें।';

  @override
  String get alertIoExpanderFaultSystemDid =>
      'सभी पंप और मिस्ट अवरुद्ध हैं। एरेटर अपनी फ़ेल-सेफ़ वायरिंग से चालू रहता है।';

  @override
  String get alertIoExpanderFaultWhatToDo =>
      'कंट्रोल बॉक्स की वायरिंग और I²C एक्सपैंडर कनेक्शन जाँचें।';

  @override
  String get alertClockUnsyncedTitle => 'समय सिंक नहीं है';

  @override
  String get alertClockUnsyncedBody =>
      'कंट्रोलर को समय मिलने तक निर्धारित सिंचाई रुकी हुई है।';

  @override
  String get alertClockUnsyncedSystemDid =>
      'निर्धारित सिंचाई रुकी है और कमांड अस्वीकार किए जा रहे हैं।';

  @override
  String get alertClockUnsyncedWhatToDo =>
      'कंट्रोलर का नेटवर्क कनेक्शन जाँचें ताकि उसे समय मिल सके।';

  @override
  String get alertWaterPhTitle => 'pH आपकी सीमा से बाहर';

  @override
  String alertWaterPhBody({
    required String value,
    required String min,
    required String max,
  }) {
    return 'मापा गया $value — आपकी सीमा $min–$max है। अपने टेस्ट किट और स्थानीय मार्गदर्शन से जाँचें।';
  }

  @override
  String get alertWaterAmmoniaTitle => 'अमोनिया आपकी सीमा से बाहर';

  @override
  String alertWaterAmmoniaBody({required String value, required String max}) {
    return 'मापा गया $value ppm — आपकी सीमा $max ppm है। मछलियाँ डालने से पहले स्थानीय विस्तार मार्गदर्शन का पालन करें।';
  }

  @override
  String get alertWaterNitriteTitle => 'नाइट्राइट आपकी सीमा से बाहर';

  @override
  String alertWaterNitriteBody({required String value, required String max}) {
    return 'मापा गया $value ppm — आपकी सीमा $max ppm है। मछलियाँ डालने से पहले स्थानीय विस्तार मार्गदर्शन का पालन करें।';
  }

  @override
  String get alertWaterSystemDid =>
      'इस परीक्षण के साथ पानी की गुणवत्ता की चेतावनी दर्ज की गई। मछली टैंक में कोई पानी नहीं जोड़ा गया।';

  @override
  String get alertUnknownTitle => 'अलर्ट';

  @override
  String get alertUnknownBody =>
      'आपके फ़ार्म के लिए एक अलर्ट आया है। विवरण के लिए इसे खोलें।';

  @override
  String get alertUnknownSystemDid => 'अलर्ट दर्ज किया गया।';

  @override
  String get alertUnknownWhatToDo =>
      'फ़ार्म की स्थिति जाँचें और फिर कोशिश करें।';

  @override
  String get waterTitle => 'पानी';

  @override
  String get waterModelFishBadge => 'मॉडल मछली';

  @override
  String get waterSafetyRainNotFishReady =>
      'बारिश का पानी मछलियों के लिए तैयार नहीं है। मछलियों के साथ उपयोग से पहले परीक्षण करें। यह ऐप मछली टैंक को अपने आप नहीं भरेगा।';

  @override
  String get waterSourcesTitle => 'पानी के स्रोत और मछली लूप';

  @override
  String get waterRainTank => 'बारिश का टैंक';

  @override
  String get waterFishTankTemp => 'मछली टैंक का तापमान';

  @override
  String waterFishTempWithin({
    required String tempC,
    required String min,
    required String max,
  }) {
    return '$tempC °C · $min–$max °C के भीतर';
  }

  @override
  String waterFishTempAbove({
    required String tempC,
    required String min,
    required String max,
  }) {
    return '$tempC °C · $min–$max °C से ऊपर';
  }

  @override
  String waterFishTempBelow({
    required String tempC,
    required String min,
    required String max,
  }) {
    return '$tempC °C · $min–$max °C से नीचे';
  }

  @override
  String get waterFishTempUnavailable => 'तापमान उपलब्ध नहीं';

  @override
  String get waterFishBandHelper =>
      'मॉडल मछलियों के लिए सांकेतिक — अपनी प्रजाति के लिए सीमा सेट करें।';

  @override
  String get waterSump => 'सम्प';

  @override
  String get waterEstop => 'आपातकालीन स्टॉप';

  @override
  String get waterReturnPump => 'रिटर्न पंप';

  @override
  String get waterAerator => 'एरेटर';

  @override
  String get waterStatusOk => 'ठीक';

  @override
  String get waterStatusLow => 'कम';

  @override
  String get waterStatusEngaged => 'चालू';

  @override
  String get waterStatusOn => 'चालू';

  @override
  String get waterStatusOff => 'बंद';

  @override
  String get waterStatusPaused => 'रखरखाव के लिए रुका';

  @override
  String get waterStatusUnavailable => 'उपलब्ध नहीं';

  @override
  String get waterQualityTitle => 'पानी की गुणवत्ता';

  @override
  String get waterLatestTestTitle => 'नवीनतम परीक्षण';

  @override
  String get waterNoTestsTitle => 'अभी कोई पानी परीक्षण नहीं';

  @override
  String get waterNoTestsBody =>
      'रिकॉर्ड शुरू करने के लिए अपना पहला परीक्षण दर्ज करें।';

  @override
  String get waterRecentTestsTitle => 'हाल के परीक्षण';

  @override
  String get waterTestSaved => 'पानी परीक्षण सहेजा गया।';

  @override
  String get waterSaveOffline =>
      'पानी परीक्षण सहेजने के लिए इंटरनेट से कनेक्ट करें।';

  @override
  String get waterGuidanceTitle => 'क्या करें';

  @override
  String get waterGuidanceOnly =>
      'केवल मार्गदर्शन — अपने स्थानीय विस्तार या टेस्ट-किट निर्देशों का पालन करें।';

  @override
  String get waterTestDemoSeeded => 'डेमो — सीड किया गया';

  @override
  String get waterLogTestAction => 'पानी परीक्षण दर्ज करें';

  @override
  String waterRangePh({required String min, required String max}) {
    return 'आपकी सीमा: $min–$max';
  }

  @override
  String waterRangeMax({required String max}) {
    return 'आपकी सीमा: $max या कम';
  }

  @override
  String get waterTestDetailTitle => 'पानी परीक्षण';

  @override
  String get waterTestDetailsTitle => 'परीक्षण विवरण';

  @override
  String get waterTestRecordedAt => 'दर्ज किया गया';

  @override
  String get waterTestYourRange => 'आपकी सीमा';

  @override
  String get waterTestPh => 'pH';

  @override
  String get waterTestAmmonia => 'अमोनिया';

  @override
  String get waterTestNitrite => 'नाइट्राइट';

  @override
  String get waterTestTemp => 'तापमान';

  @override
  String get waterTestWithinRange => 'सीमा के भीतर';

  @override
  String get waterTestAboveRange => 'आपकी सीमा से ऊपर';

  @override
  String get waterTestBelowRange => 'आपकी सीमा से नीचे';

  @override
  String get waterTestOutOfRange => 'सीमा से बाहर';

  @override
  String get waterGuidancePh =>
      'pH 6.5–8.5 से बाहर है। दोबारा परीक्षण करें और स्थानीय विस्तार या टेस्ट-किट निर्देशों का पालन करें।';

  @override
  String get waterGuidanceAmmonia =>
      'अमोनिया 0.25 ppm से ऊपर है। मछलियाँ डालने से पहले स्थानीय विस्तार मार्गदर्शन का पालन करें।';

  @override
  String get waterGuidanceNitrite =>
      'नाइट्राइट 0.25 ppm से ऊपर है। मछलियाँ डालने से पहले स्थानीय विस्तार मार्गदर्शन का पालन करें।';

  @override
  String get waterTestNotFound => 'यह पानी परीक्षण अब उपलब्ध नहीं है।';

  @override
  String get logTestTitle => 'पानी परीक्षण दर्ज करें';

  @override
  String get logTestDateTime => 'दिनांक और समय';

  @override
  String get logTestDateTimeHelper =>
      'पिछले 7 दिनों के भीतर और भविष्य में नहीं।';

  @override
  String get logTestDateTimeError =>
      'पिछले 7 दिनों के भीतर और भविष्य में न हो ऐसा समय चुनें।';

  @override
  String get logTestPickDateTime => 'दिनांक और समय चुनें';

  @override
  String get logTestPhLabel => 'pH';

  @override
  String get logTestAmmoniaLabel => 'अमोनिया (ppm)';

  @override
  String get logTestNitriteLabel => 'नाइट्राइट (ppm)';

  @override
  String get logTestTempLabel => 'तापमान (°C, वैकल्पिक)';

  @override
  String get logTestTempHelper => 'वैकल्पिक। अनुमत सीमा: 0–45 °C।';

  @override
  String get logTestNotesLabel => 'नोट्स (वैकल्पिक)';

  @override
  String get logTestNotesHelper => '500 अक्षरों तक।';

  @override
  String get logTestRequired => 'यह फ़ील्ड आवश्यक है।';

  @override
  String get logTestInvalidNumber => 'संख्या दर्ज करें।';

  @override
  String logTestRangeError({required String min, required String max}) {
    return '$min और $max के बीच मान दर्ज करें।';
  }

  @override
  String get logTestOutOfRangeAbove =>
      'इसे आपकी सीमा से ऊपर के रूप में चिह्नित किया जाएगा।';

  @override
  String get logTestOutOfRangeBelow =>
      'इसे आपकी सीमा से नीचे के रूप में चिह्नित किया जाएगा।';

  @override
  String get logTestSaveButton => 'परीक्षण सहेजें';

  @override
  String get logTestSaving => 'सहेजा जा रहा है…';

  @override
  String get logTestNotesTooLong => 'नोट्स 500 अक्षरों या कम होने चाहिए।';

  @override
  String get insightsTitle => 'इनसाइट्स';

  @override
  String get trialListTitle => 'पानी ट्रायल';

  @override
  String get trialStatusRunning => 'चल रहा है';

  @override
  String get trialStatusCompleted => 'पूरा हुआ';

  @override
  String get trialStatusDraft => 'ड्राफ़्ट';

  @override
  String trialContextDays({required int historyDays}) {
    return '$historyDays दिन + आज';
  }

  @override
  String get trialSeededChip => 'डेमो — सीड इतिहास';

  @override
  String get trialDetailTitle => 'ट्रायल';

  @override
  String get trialCardOpen => 'ट्रायल खोलें';

  @override
  String get trialArmFixed => 'निश्चित समय';

  @override
  String get trialArmSensor => 'सेंसर-आधारित';

  @override
  String get trialScheduleTitle => 'समय-सारणी';

  @override
  String trialScheduleValue({required int durationS, required String times}) {
    return '$times पर $durationS सेकंड';
  }

  @override
  String get trialThresholdsTitle => 'सीमाएँ';

  @override
  String trialThresholdsValue({required int onBelow, required int offAbove}) {
    return '$onBelow% / $offAbove%';
  }

  @override
  String get trialFlowLabel => 'प्रवाह';

  @override
  String trialFlowValue({required String lpm}) {
    return '$lpm L/min';
  }

  @override
  String get trialFlowNotCalibrated => 'कैलिब्रेट नहीं';

  @override
  String get trialRuntimeLabel => 'कुल रनटाइम';

  @override
  String get trialEstimatedLitres => 'अनुमानित लीटर';

  @override
  String get trialHistoryLabel => 'सीड इतिहास';

  @override
  String get trialTodayLive => 'आज लाइव';

  @override
  String get trialTodayTitle => 'आज का रनटाइम';

  @override
  String get trialTodaySeededNote => 'आज का रनटाइम सीड मानों का उपयोग करता है।';

  @override
  String get trialStartDateLabel => 'आरंभ तिथि';

  @override
  String get trialEndDateLabel => 'समाप्ति तिथि';

  @override
  String trialDeltaLess({required String litres}) {
    return 'सेंसर आर्म ने अब तक $litres L कम इस्तेमाल किया (अनुमानित)';
  }

  @override
  String trialDeltaMore({required String litres}) {
    return 'सेंसर आर्म ने अब तक $litres L अधिक इस्तेमाल किया (अनुमानित)';
  }

  @override
  String get trialDeltaSame =>
      'दोनों आर्म्स ने अब तक लगभग समान इस्तेमाल किया (अनुमानित)';

  @override
  String get trialDeltaUnavailable =>
      'लीटर की तुलना के लिए प्रवाह कैलिब्रेशन जोड़ें।';

  @override
  String get trialMethodNote =>
      'अनुमानित पानी = पंप चलने का समय × मापा गया प्रवाह दर (L/min)। यह छोटा ट्रायल दो छोटी क्यारियों की तुलना करता है; यह उपज अंतर सिद्ध नहीं करता।';

  @override
  String get trialLimitationsTitle => 'सीमाएँ';

  @override
  String get trialLimitationsBody =>
      'छोटा नमूना, एक स्थल, मौसम में बदलाव, रनटाइम-आधारित अनुमान। यह उपज सलाह नहीं है।';

  @override
  String get trialNoTrialTitle => 'अभी कोई ट्रायल नहीं';

  @override
  String get trialNoTrialBody =>
      'इस फ़ार्म के लिए ट्रायल सेट होने पर वह यहाँ दिखेगा।';

  @override
  String get moreTitle => 'अधिक';

  @override
  String get roleLabel => 'भूमिका';

  @override
  String get roleOwner => 'मालिक';

  @override
  String get roleOperator => 'ऑपरेटर';

  @override
  String get roleViewer => 'दर्शक';

  @override
  String get moreDeviceInfo => 'डिवाइस जानकारी';

  @override
  String get moreDeviceInfoSubtitle => 'कंट्रोलर, फ़र्मवेयर और कनेक्शन';

  @override
  String get moreAutomations => 'स्वचालन';

  @override
  String get moreAutomationsSubtitle => 'सीमाएँ और नियम (केवल पढ़ने के लिए)';

  @override
  String get moreLanguage => 'भाषा';

  @override
  String get moreLanguageSubtitle => 'ऐप की भाषा';

  @override
  String get moreAppearance => 'दिखावट';

  @override
  String get moreAppearanceSubtitle => 'हल्का या गहरा थीम';

  @override
  String get moreHelpSafety => 'सहायता और सुरक्षा';

  @override
  String get moreHelpSafetySubtitle => 'सुरक्षा नोट्स और पानी कैसे काम करता है';

  @override
  String get moreAbout => 'ऐप के बारे में';

  @override
  String get moreAboutSubtitle => 'ऐप संस्करण और वातावरण';

  @override
  String get moreSignOut => 'साइन आउट करें';

  @override
  String moreDemoFooter({
    required String version,
    required String environment,
  }) {
    return 'संस्करण $version · $environment';
  }

  @override
  String get moreEnvironmentDemo => 'डेमो वातावरण';

  @override
  String get appearanceTitle => 'दिखावट';

  @override
  String get appearanceSystem => 'डिवाइस सेटिंग उपयोग करें';

  @override
  String get appearanceLight => 'हल्का';

  @override
  String get appearanceDark => 'गहरा';

  @override
  String get signOutConfirmTitle => 'Farm Loop से साइन आउट करें?';

  @override
  String get signOutConfirmBody =>
      'इस फ़ोन पर कैश किया गया फ़ार्म डेटा मिटा दिया जाएगा। आपको फिर से साइन इन करना होगा।';

  @override
  String get signOutConfirmButton => 'साइन आउट करें';

  @override
  String get signOutStayButton => 'साइन इन रहें';

  @override
  String get deviceInfoTitle => 'डिवाइस जानकारी';

  @override
  String get deviceInfoName => 'डिवाइस का नाम';

  @override
  String get deviceInfoId => 'डिवाइस ID';

  @override
  String get deviceInfoHardwareRev => 'हार्डवेयर संस्करण';

  @override
  String get deviceInfoFirmware => 'फ़र्मवेयर';

  @override
  String get deviceInfoSource => 'डेटा स्रोत';

  @override
  String get deviceInfoConnection => 'कनेक्शन';

  @override
  String get deviceInfoOnline => 'ऑनलाइन';

  @override
  String get deviceInfoOffline => 'ऑफ़लाइन';

  @override
  String get deviceInfoLastSeen => 'अंतिम बार देखा गया';

  @override
  String get deviceInfoSignal => 'वाई-फ़ाई सिग्नल';

  @override
  String deviceInfoSignalValue({required int dbm}) {
    return '$dbm dBm';
  }

  @override
  String get deviceInfoNotReported => 'रिपोर्ट नहीं किया गया';

  @override
  String get deviceInfoConfigVersion => 'लागू कॉन्फ़िग संस्करण';

  @override
  String get deviceInfoConfigHash => 'लागू कॉन्फ़िग हैश';

  @override
  String get deviceInfoLatestConfigVersion => 'नवीनतम कॉन्फ़िग संस्करण';

  @override
  String get deviceInfoConfigApplied => 'लागू';

  @override
  String get deviceInfoConfigPending => 'डिवाइस की प्रतीक्षा';

  @override
  String get deviceInfoReadOnlyNote =>
      'इस रिलीज़ में यह जानकारी केवल पढ़ने के लिए है।';

  @override
  String get deviceInfoNoDevice => 'अभी कोई डिवाइस जानकारी उपलब्ध नहीं है।';

  @override
  String get automationsTitle => 'स्वचालन';

  @override
  String get automationsNote =>
      'संपादन पायलट रिलीज़ में आ रहा है। डिवाइस इन नियमों को स्थानीय रूप से चला रहा है।';

  @override
  String get automationsIrrigationTitle => 'सिंचाई';

  @override
  String get automationsIrrigationExplain =>
      'मिट्टी की नमी शुरू स्तर से नीचे जाने पर ज़ोन को अपने आप पानी मिलता है और रुकने के स्तर पर रुक जाता है।';

  @override
  String get automationsMistTitle => 'मिस्ट';

  @override
  String get automationsMistExplain =>
      'हवा की नमी कम होने पर मिस्ट चलता है। हवा सेंसर खराब होने पर रुक जाता है।';

  @override
  String get automationsAquaponicsTitle => 'एक्वापोनिक्स';

  @override
  String get automationsAquaponicsExplain =>
      'रिटर्न पंप और एरेटर मछली लूप चलाए रखते हैं। बिजली या नियंत्रण विफल होने पर एरेटर चालू रहने के लिए वायर्ड है।';

  @override
  String get automationsTankTempTitle => 'मछली टैंक का तापमान';

  @override
  String get automationsTankTempExplain =>
      'तापमान की निगरानी केवल चेतावनियों के लिए की जाती है। कोई स्वचालित हीटिंग या कूलिंग नहीं है।';

  @override
  String get automationsSamplingTitle => 'नमूनाकरण';

  @override
  String get automationsSamplingExplain =>
      'कंट्रोलर सेंसर कितनी बार पढ़ता है और अपनी स्थिति कितनी बार प्रकाशित करता है।';

  @override
  String get automationsSafetyTitle => 'सुरक्षा';

  @override
  String get automationsSafetyExplain =>
      'कोई भी कमांड चलने से पहले कंट्रोलर पर लागू सुरक्षा सीमाएँ।';

  @override
  String automationsManualMax({required int seconds}) {
    return 'मैनुअल रन अधिकतम: $seconds सेकंड';
  }

  @override
  String automationsZoneRule({
    required int zone,
    required int onBelow,
    required int offAbove,
  }) {
    return 'ज़ोन $zone: $onBelow% से नीचे पानी, $offAbove% पर रोकें';
  }

  @override
  String automationsLimits({
    required int maxRunS,
    required int cooldownS,
    required int dailyS,
  }) {
    return 'प्रति रन अधिकतम $maxRunS सेकंड · कूलडाउन $cooldownS सेकंड · दैनिक सीमा $dailyS सेकंड';
  }

  @override
  String automationsCalibration({required int dry, required int wet}) {
    return 'कैलिब्रेशन: सूखा $dry · गीला $wet (कच्चा)';
  }

  @override
  String automationsMistRule({required int onBelow, required int offAbove}) {
    return 'नमी $onBelow% से नीचे होने पर मिस्ट और $offAbove% से ऊपर रुकें';
  }

  @override
  String automationsMistManualMax({required int seconds}) {
    return 'मैनुअल मिस्ट अधिकतम: $seconds सेकंड';
  }

  @override
  String get automationsReturnPumpModeOn =>
      'रिटर्न पंप: हमेशा चालू, सम्प फ़्लोट से सुरक्षित';

  @override
  String automationsAeratorPauseMax({required int seconds}) {
    return 'एरेटर विराम अधिकतम: $seconds सेकंड (केवल रखरखाव)';
  }

  @override
  String automationsReturnPauseMax({required int seconds}) {
    return 'रिटर्न पंप विराम अधिकतम: $seconds सेकंड (केवल रखरखाव)';
  }

  @override
  String automationsTankTempRange({required String min, required String max}) {
    return 'सुरक्षित सीमा: $min–$max °C';
  }

  @override
  String automationsTankTempOffset({required String offset}) {
    return 'सेंसर ऑफ़सेट: $offset °C';
  }

  @override
  String automationsSamplingSensors({required int ms}) {
    return 'सेंसर हर $ms ms';
  }

  @override
  String automationsSamplingTemp({required int ms}) {
    return 'टैंक तापमान हर $ms ms';
  }

  @override
  String automationsSamplingPublish({required int s}) {
    return 'स्थिति हर $s सेकंड प्रकाशित';
  }

  @override
  String automationsSamplingRetain({required int s}) {
    return 'स्थिति हर $s सेकंड बनाए रखी जाती है';
  }

  @override
  String automationsSafetyTtl({required int s}) {
    return 'कमांड $s सेकंड बाद समाप्त';
  }

  @override
  String automationsSafetyFloat({required int ms}) {
    return 'कम पानी डिबाउंस: $ms ms';
  }

  @override
  String automationsSafetyEstop({required int ms}) {
    return 'आपातकालीन स्टॉप डिबाउंस: $ms ms';
  }

  @override
  String get automationsUnavailable => 'स्वचालन सेटिंग्स अभी उपलब्ध नहीं हैं।';

  @override
  String get languageTitle => 'भाषा';

  @override
  String get languageHelper => 'और भाषाएँ बाद में आएँगी।';

  @override
  String languageChanged({required String language}) {
    return 'भाषा $language हो गई';
  }

  @override
  String get helpTitle => 'सहायता और सुरक्षा';

  @override
  String get helpRainTitle => 'बारिश का पानी मछलियों के लिए तैयार नहीं';

  @override
  String get helpRainBody =>
      'बारिश का पानी छत से इकट्ठा करके बारिश के टैंक में रखा जाता है। मछलियों के साथ उपयोग से पहले उसका परीक्षण करें। ऐप मछली टैंक को कभी अपने आप नहीं भरता।';

  @override
  String get helpModelFishTitle => 'केवल मॉडल मछलियाँ';

  @override
  String get helpModelFishBody =>
      'यह फ़ार्म मॉडल मछलियों के लिए सेट है। एरेशन निगरानी, बैकअप बिजली और नया आपातकालीन स्टॉप तैयार होने तक जीवित मछलियाँ न डालें।';

  @override
  String get helpEstimatedTitle => 'अनुमानित पानी उपयोग';

  @override
  String get helpEstimatedBody =>
      'पानी उपयोग का अनुमान पंप चलने का समय × मापा गया प्रवाह दर (L/min) से लगाया जाता है। यह फ़्लो-मीटर माप नहीं है।';

  @override
  String get helpEstopTitle => 'आपातकालीन स्टॉप और बिजली कटौती';

  @override
  String get helpEstopBody =>
      'आपातकालीन स्टॉप पंप, मिस्ट और रिटर्न पंप बंद कर देता है। एरेटर चालू रहता है। कंट्रोलर की बिजली या कनेक्शन जाने पर वह अपने सुरक्षा नियम और स्वचालन स्थानीय रूप से चलाता रहता है।';

  @override
  String get helpOfflineTitle => 'जब आप ऑफ़लाइन हों';

  @override
  String get helpOfflineBody =>
      'आप अंतिम सहेजा डेटा देख सकते हैं, लेकिन पंप नियंत्रण और पानी परीक्षण सहेजने के लिए कनेक्शन चाहिए। कमांड कभी बाद के लिए कतार में नहीं रखे जाते।';

  @override
  String get helpIrrigationTitle => 'स्वचालित सिंचाई कैसे काम करती है';

  @override
  String get helpIrrigationBody =>
      'मिट्टी की नमी शुरू स्तर से नीचे आने पर कंट्रोलर ज़ोन को पानी देता है और रुकने के स्तर पर रोक देता है। बारिश का पानी कम, आपातकालीन स्टॉप चालू या नियंत्रण खराबी सिंचाई को रोक देती है।';

  @override
  String get aboutTitle => 'Farm Loop के बारे में';

  @override
  String get aboutDescription =>
      'Farm Loop आपको खेत पर पानी, मिट्टी और मछलियों पर नज़र रखने में मदद करता है, और ज़रूरत पड़ने पर ही पानी देता है।';

  @override
  String get aboutVersionLabel => 'संस्करण';

  @override
  String get aboutEnvironmentLabel => 'वातावरण';

  @override
  String get aboutH0Note =>
      'यह H0 24-घंटे वाला वर्टिकल स्लाइस है — एक डेमो बिल्ड, पूरा व्यावसायिक उत्पाद नहीं।';

  @override
  String get aboutFontsNote =>
      'फ़ॉन्ट: Manrope, Inter, Noto Sans Devanagari और Noto Sans Telugu (SIL Open Font License)।';
}
