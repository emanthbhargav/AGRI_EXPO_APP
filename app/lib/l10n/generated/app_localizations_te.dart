// ignore: unused_import
import 'package:intl/intl.dart' as intl;

import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for Telugu (`te`).
class AppLocalizationsTe extends AppLocalizations {
  AppLocalizationsTe([String locale = 'te']) : super(locale);

  @override
  String get appName => 'Farm Loop';

  @override
  String get tagline => 'మీ నీటిని చూడండి. తక్కువతో పండించండి.';

  @override
  String versionFooter({required String version, required String build}) {
    return 'v$version ($build)';
  }

  @override
  String get demoBuildFooter => 'డెమో బిల్డ్';

  @override
  String get languageButton => 'English · हिन्दी · తెలుగు';

  @override
  String get languageEnglish => 'English';

  @override
  String get languageHindi => 'हिन्दी';

  @override
  String get languageTelugu => 'తెలుగు';

  @override
  String get actionRetry => 'మళ్లీ ప్రయత్నించండి';

  @override
  String get actionCancel => 'రద్దు చేయండి';

  @override
  String get actionBack => 'వెనుకకు';

  @override
  String get actionClose => 'మూసివేయండి';

  @override
  String get actionView => 'చూడండి';

  @override
  String get actionSeeAll => 'అన్నీ చూడండి';

  @override
  String get actionSignOut => 'సైన్ అవుట్';

  @override
  String get actionOk => 'సరే';

  @override
  String get actionRefresh => 'రిఫ్రెష్ చేయండి';

  @override
  String get actionSave => 'సేవ్ చేయండి';

  @override
  String get loadingLabel => 'లోడ్ అవుతోంది…';

  @override
  String get placeholderComingSoon => 'త్వరలో వస్తోంది';

  @override
  String get placeholderBody =>
      'ఈ స్క్రీన్ ఈ డెమో బిల్డ్ తదుపరి అప్‌డేట్‌లో అందుబాటులో ఉంటుంది.';

  @override
  String get navHome => 'హోమ్';

  @override
  String get navZones => 'జోన్‌లు';

  @override
  String get navWater => 'నీరు';

  @override
  String get navInsights => 'ఇన్‌సైట్స్';

  @override
  String get navMore => 'మరిన్ని';

  @override
  String get chipLive => 'లైవ్';

  @override
  String get chipDemo => 'డెమో';

  @override
  String get chipOffline => 'ఆఫ్‌లైన్';

  @override
  String get modeAuto => 'ఆటో';

  @override
  String get modeManual => 'మాన్యువల్';

  @override
  String get modeMaintenance => 'నిర్వహణ';

  @override
  String get timeJustNow => 'ఇప్పుడే';

  @override
  String timeSecondsAgo({required int count}) {
    return '$count సెకన్ల క్రితం';
  }

  @override
  String timeMinutesAgo({required int count}) {
    return '$count నిమిషాల క్రితం';
  }

  @override
  String timeHoursAgo({required int count}) {
    return '$count గంటల క్రితం';
  }

  @override
  String timeDaysAgo({required int count}) {
    return '$count రోజుల క్రితం';
  }

  @override
  String get timeUnknown => 'సమయం తెలియదు';

  @override
  String lastUpdatedLabel({required String age}) {
    return 'చివరి నవీకరణ $age';
  }

  @override
  String sourceLabel({required String source}) {
    return 'మూలం: $source';
  }

  @override
  String get sourceDevice => 'పరికరం';

  @override
  String get sourceSimulator => 'సిమ్యులేటర్ (డెమో)';

  @override
  String get sourceSeed => 'సీడ్ చేసిన డెమో డేటా';

  @override
  String get sourceWorker => 'బ్యాకెండ్';

  @override
  String get sourceRpc => 'నీటి పరీక్ష తనిఖీ';

  @override
  String get signInEmailLabel => 'ఇమెయిల్';

  @override
  String get signInEmailHint => 'farmer@example.com';

  @override
  String get signInPasswordLabel => 'పాస్‌వర్డ్';

  @override
  String get signInShowPassword => 'పాస్‌వర్డ్ చూపించు';

  @override
  String get signInHidePassword => 'పాస్‌వర్డ్ దాచు';

  @override
  String get signInButton => 'సైన్ ఇన్';

  @override
  String get signInSigningIn => 'సైన్ ఇన్ అవుతోంది…';

  @override
  String get signInDemoButton => '?????? ???? ??? ??????';

  @override
  String get signInEmailRequired => 'మీ ఇమెయిల్ చిరునామా నమోదు చేయండి.';

  @override
  String get signInEmailInvalid => 'చెల్లుబాటు అయ్యే ఇమెయిల్ నమోదు చేయండి.';

  @override
  String get signInPasswordRequired => 'మీ పాస్‌వర్డ్ నమోదు చేయండి.';

  @override
  String get signInInvalidCredentialsTitle => 'సైన్ ఇన్ కాలేదు';

  @override
  String get signInInvalidCredentialsBody => 'ఇమెయిల్ లేదా పాస్‌వర్డ్ తప్పు.';

  @override
  String get signInNetworkTitle => 'Farm Loopను చేరుకోలేకపోయాము';

  @override
  String get signInNetworkBody => 'మీ కనెక్షన్ తనిఖీ చేసి మళ్లీ ప్రయత్నించండి.';

  @override
  String get signInLanguageSheetTitle => 'భాష';

  @override
  String get configErrorTitle => 'యాప్ కాన్ఫిగర్ కాలేదు';

  @override
  String configErrorBody({required String missing}) {
    return 'ఈ బిల్డ్‌లో అవసరమైన సెట్టింగ్‌లు లేవు: $missing.';
  }

  @override
  String get configErrorHint =>
      'SUPABASE_URL, SUPABASE_ANON_KEY మరియు SITE_ID కోసం --dart-define తో మళ్లీ బిల్డ్ చేయండి.';

  @override
  String get demoRibbonSimulated => 'డెమో — సిమ్యులేటెడ్ పరికరం';

  @override
  String get demoRibbonSeeded => 'డెమో — సీడ్ చేసిన డేటా';

  @override
  String offlineBanner({required String age}) {
    return 'ఆఫ్‌లైన్ — చివరి నవీకరణ $age';
  }

  @override
  String get offlineBannerNoData => 'ఆఫ్‌లైన్ — ఇంకా సేవ్ చేసిన డేటా లేదు';

  @override
  String staleBanner({required String age}) {
    return 'చివరి నవీకరణ $age — రీడింగ్‌లు పాతవి కావచ్చు';
  }

  @override
  String get offlineHelper =>
      'మీరు ఆఫ్‌లైన్‌లో ఉన్నారు. చివరి నవీకరణను చూడవచ్చు, కానీ పంప్ నియంత్రణలకు కనెక్షన్ అవసరం.';

  @override
  String get offlineNoCacheTitle => 'ఇంకా సేవ్ చేసిన డేటా లేదు';

  @override
  String get offlineNoCacheBody =>
      'మొదటిసారి మీ ఫార్మ్‌ను లోడ్ చేయడానికి ఇంటర్నెట్‌కు కనెక్ట్ అవ్వండి.';

  @override
  String get refreshFailed =>
      'రిఫ్రెష్ కాలేదు. చివరిగా సేవ్ చేసిన డేటా చూపుతోంది.';

  @override
  String get reconnecting => 'మళ్లీ కనెక్ట్ అవుతోంది…';

  @override
  String get alertsTitle => 'హెచ్చరికలు';

  @override
  String get alertsBellTooltip => 'హెచ్చరికలు';

  @override
  String get alertsBellSemanticsNone => 'హెచ్చరికలు, ఏవీ తెరిచి లేవు';

  @override
  String alertsBellSemantics({required int count}) {
    return 'హెచ్చరికలు, $count తెరిచి ఉన్నాయి';
  }

  @override
  String get homeLoopTitle => 'మీ ఫార్మ్ లూప్';

  @override
  String get loopWaterTitle => 'నీరు';

  @override
  String get loopFishTitle => 'చేపలు';

  @override
  String get loopWasteTitle => 'వ్యర్థం';

  @override
  String get loopWaterOk => 'ట్యాంక్ సరే';

  @override
  String get loopWaterLow => 'ట్యాంక్ తక్కువ';

  @override
  String get loopUnavailable => 'అందుబాటులో లేదు';

  @override
  String loopFishOk({required String temp}) {
    return '$temp °C · మోడల్ చేపలు';
  }

  @override
  String loopFishTooWarm({required String temp}) {
    return '$temp °C · చాలా వేడి';
  }

  @override
  String loopFishTooCool({required String temp}) {
    return '$temp °C · చాలా చల్లగా';
  }

  @override
  String get loopWasteOk => 'కంపోస్ట్ అవుతోంది';

  @override
  String loopStripSemantics({required String title, required String status}) {
    return '$title: $status';
  }

  @override
  String get homeAlertsAllClear => 'అంతా సరిగ్గా ఉంది';

  @override
  String get homeWarningsOne => '1 హెచ్చరిక';

  @override
  String homeWarningsCount({required int count}) {
    return '$count హెచ్చరికలు';
  }

  @override
  String get homeWaterTodayTitle => 'ఈరోజు వాడిన నీరు';

  @override
  String get estimatedLabel => 'అంచనా';

  @override
  String get homePumpTime => 'పంప్ సమయం';

  @override
  String get homeWaterNotCalibrated => 'కాలిబ్రేట్ చేయలేదు';

  @override
  String get homeWaterMethodNote =>
      'అంచనా నీరు = పంప్ నడిచిన సమయం × కొలిచిన ప్రవాహ రేటు.';

  @override
  String pumpTimeValue({required int minutes, required int seconds}) {
    return '$minutes నిమిషాలు $seconds సెకన్లు';
  }

  @override
  String pumpTimeHoursMinutes({required int hours, required int minutes}) {
    return '$hours గంటలు $minutes నిమిషాలు';
  }

  @override
  String litresValue({required String litres}) {
    return '$litres L';
  }

  @override
  String get homeZonesTitle => 'జోన్‌లు';

  @override
  String get homeQuickActionsTitle => 'త్వరిత చర్యలు';

  @override
  String get quickActionWaterZone => 'జోన్‌కు నీరు ఇవ్వండి';

  @override
  String get quickActionLogWaterTest => 'నీటి పరీక్ష నమోదు చేయండి';

  @override
  String get quickActionViewTrial => 'ట్రయల్ చూడండి';

  @override
  String get homeEmptyTitle => 'ఇంకా ఫార్మ్ డేటా లేదు';

  @override
  String get homeEmptyBody =>
      'ఇంటర్నెట్‌కు కనెక్ట్ అయి రిఫ్రెష్ కోసం క్రిందికి లాగండి.';

  @override
  String get homeErrorTitle => 'ఫార్మ్ డేటా లోడ్ కాలేదు';

  @override
  String get zonesTitle => 'జోన్‌లు';

  @override
  String get zonesHelper =>
      'నేల తేమ ప్రతి ప్రోబ్ యొక్క పొడి/తడి కాలిబ్రేషన్ నుండి సాపేక్ష సూచిక.';

  @override
  String get zonesPausedBanner =>
      'నీటిపారుదల నిలిచింది — వర్షపు ట్యాంక్ తక్కువగా ఉంది.';

  @override
  String zoneName({required int zone}) {
    return 'జోన్ $zone';
  }

  @override
  String get zoneStatusOk => 'సరే';

  @override
  String get zoneStatusDry => 'పొడి';

  @override
  String get zoneStatusWatering => 'నీరు అందుతోంది';

  @override
  String get zoneStatusBlocked => 'నిరోధించబడింది';

  @override
  String get zoneStatusSensorUnavailable => 'సెన్సార్ అందుబాటులో లేదు';

  @override
  String get zoneBlockedRainLow => 'నిరోధించబడింది — వర్షపు ట్యాంక్ తక్కువ';

  @override
  String get zoneBlockedEstop =>
      'నిరోధించబడింది — ఎమర్జెన్సీ స్టాప్ ఆన్‌లో ఉంది';

  @override
  String get zoneBlockedExpander =>
      'నిరోధించబడింది — కంట్రోల్ ఎక్స్‌పాండర్ లోపం';

  @override
  String get zoneBlockedDailyLimit =>
      'నిరోధించబడింది — రోజువారీ పరిమితి చేరింది';

  @override
  String get zoneBlockedGeneric => 'నిరోధించబడింది';

  @override
  String get zoneMoistureLabel => 'నేల తేమ';

  @override
  String zoneThresholdWaterBelow({required int onBelow}) {
    return '$onBelow% కంటే తక్కువైతే నీరు ఇవ్వండి';
  }

  @override
  String zoneThresholdStopAt({required int offAbove}) {
    return '$offAbove% వద్ద ఆపండి';
  }

  @override
  String zoneThresholdSemantics({
    required int zone,
    required int pct,
    required int onBelow,
    required int offAbove,
  }) {
    return 'జోన్ $zone నేల తేమ $pct శాతం. $onBelow కంటే తక్కువైతే నీరు ఇవ్వండి, $offAbove వద్ద ఆపండి.';
  }

  @override
  String zoneSensorRaw({required int raw}) {
    return 'ముడి విలువ $raw';
  }

  @override
  String get zoneSensorInvalidHelper =>
      'రీడింగ్ చెల్లదు. ఈ జోన్ స్వయంచాలక నీటిపారుదల నిలిచింది.';

  @override
  String get zonePumpCardTitle => 'పంప్';

  @override
  String get zoneStateLabel => 'స్థితి';

  @override
  String zonePumpRunning({required int remaining}) {
    return 'నడుస్తోంది — $remaining సెకన్లు మిగిలాయి';
  }

  @override
  String get zoneWaitingForDevice => 'పరికరం కోసం వేచి ఉంది…';

  @override
  String get zoneRunTodayLabel => 'ఈరోజు రన్‌టైమ్';

  @override
  String get zoneEstLitresLabel => 'ఈరోజు అంచనా లీటర్లు';

  @override
  String get zoneWaterNow => 'ఇప్పుడు నీరు ఇవ్వండి';

  @override
  String get zoneStop => 'ఆపండి';

  @override
  String get zoneStopAll => 'నీరు ఇవ్వడం ఆపండి';

  @override
  String get zoneStopRequested => 'ఆపమని అభ్యర్థించారు — పరికరం కోసం వేచి ఉంది';

  @override
  String get zoneCalibrationTitle => 'నేల కాలిబ్రేషన్ (చదవడానికి మాత్రమే)';

  @override
  String get zoneCalibrationDry => 'పొడి ముడి విలువ';

  @override
  String get zoneCalibrationWet => 'తడి ముడి విలువ';

  @override
  String get zoneIrTitle => 'మోషన్ సెన్సార్';

  @override
  String get zoneIrNoMotion => 'కదలిక కనిపించలేదు';

  @override
  String get zoneIrMotion => 'కదలిక కనిపించింది — సమాచారం కోసం మాత్రమే';

  @override
  String get zoneIrInvalid => 'మోషన్ సెన్సార్ అందుబాటులో లేదు';

  @override
  String get zoneRulesTitle => 'స్వయంచాలక నియమం';

  @override
  String zoneRuleOnBelow({required int onBelow}) {
    return 'తేమ $onBelow% కంటే తక్కువైతే నీరు ఇవ్వండి';
  }

  @override
  String zoneRuleOffAbove({required int offAbove}) {
    return '$offAbove% వద్ద ఆపండి';
  }

  @override
  String zoneRuleMaxRun({required int maxRunS}) {
    return 'గరిష్ఠ రన్ $maxRunS సెకన్లు';
  }

  @override
  String zoneRuleCooldown({required int cooldownS}) {
    return 'కూల్‌డౌన్ $cooldownS సెకన్లు';
  }

  @override
  String zoneRuleDaily({required int dailyS}) {
    return 'రోజువారీ పరిమితి $dailyS సెకన్లు';
  }

  @override
  String zoneRunSheetTitle({required int zone}) {
    return 'జోన్ $zoneకు నీరు ఇవ్వండి';
  }

  @override
  String zoneRunSheetContext({required int pct, required int onBelow}) {
    return 'నేల తేమ $pct% · ఆటో థ్రెషోల్డ్: $onBelow% కంటే తక్కువైతే నీరు';
  }

  @override
  String zoneRunSheetContextNoSensor({required int onBelow}) {
    return 'నేల తేమ అందుబాటులో లేదు · ఆటో థ్రెషోల్డ్: $onBelow% కంటే తక్కువైతే నీరు';
  }

  @override
  String get runDurationLabel => 'వ్యవధి';

  @override
  String runDurationSeconds({required int seconds}) {
    return '$seconds సెకన్లు';
  }

  @override
  String runSheetHelper({required int max}) {
    return 'సమయం ముగిసినప్పుడు పంప్ ఆటోమేటిక్‌గా ఆగుతుంది. గరిష్ఠ మాన్యువల్ రన్ $max సెకన్లు.';
  }

  @override
  String runSheetStart({required int seconds}) {
    return '$seconds సెకన్ల పాటు నీరు ఇవ్వడం ప్రారంభించండి';
  }

  @override
  String get runSheetBlockedRainLow =>
      'వర్షపు ట్యాంక్ తక్కువగా ఉంది — నీరు ఇవ్వడం నిలిచింది.';

  @override
  String get runSheetBlockedEstop =>
      'ఎమర్జెన్సీ స్టాప్ ఆన్‌లో ఉంది — నీరు ఇవ్వడం నిలిచింది.';

  @override
  String get runSheetBlockedExpander =>
      'కంట్రోల్ ఎక్స్‌పాండర్ లోపం — నీరు ఇవ్వడం నిలిచింది.';

  @override
  String get runSheetBlockedOffline =>
      'మీరు ఆఫ్‌లైన్‌లో ఉన్నారు — నీరు ఇవ్వడానికి కనెక్షన్ కావాలి.';

  @override
  String get runSheetBlockedDeviceOffline =>
      'పరికరం ఆఫ్‌లైన్‌లో ఉంది — తిరిగి కనెక్ట్ అయ్యే వరకు నీరు ఇవ్వడం అందుబాటులో లేదు.';

  @override
  String get runSheetBlockedMaintenance =>
      'నిర్వహణ మోడ్ — మాన్యువల్ నీరు ఇవ్వడం అందుబాటులో లేదు.';

  @override
  String get runSheetBlockedModeUnknown =>
      'పరికర మోడ్ అందుబాటులో లేదు — నీరు ఇవ్వడం నిలిచింది.';

  @override
  String get runSheetBlockedAlreadyRunning => 'ఈ జోన్ ఇప్పటికే నడుస్తోంది.';

  @override
  String get runSheetBlockedNotPermitted => 'మీకు నీరు ఇవ్వడానికి అనుమతి లేదు.';

  @override
  String get runSheetBlockedClock =>
      'కంట్రోలర్ సమయం సింక్ కాలేదు — నీరు ఇవ్వడం నిలిచింది.';

  @override
  String get runSheetBlockedDailyLimit =>
      'రోజువారీ పరిమితి చేరింది — నీరు ఇవ్వడం నిలిచింది.';

  @override
  String get runSheetSensorInvalidNote =>
      'నేల సెన్సార్ రీడింగ్ అందుబాటులో లేదు. మాన్యువల్ నీరు ఇవ్వడం ఇప్పటికీ అనుమతించబడింది — చూసి నీరు ఇవ్వండి.';

  @override
  String get commandSending => 'పంపుతోంది…';

  @override
  String get commandCompleted => 'పూర్తయింది';

  @override
  String get commandRejectedTitle => 'పంప్ ప్రారంభం కాలేదు';

  @override
  String get commandFailedTitle => 'చర్య విఫలమైంది';

  @override
  String get commandTimedOut => 'సమయం ముగిసింది — పరికరాన్ని తనిఖీ చేయండి';

  @override
  String get commandPumpNotStartedRainLow =>
      'పంప్ ప్రారంభం కాలేదు: వర్షపు ట్యాంక్ తక్కువగా ఉంది.';

  @override
  String commandRejectedReason({required String reason}) {
    return 'పంప్ ప్రారంభం కాలేదు: $reason.';
  }

  @override
  String get commandStopped => 'ఆపబడింది';

  @override
  String commandModePending({required String mode}) {
    return '$modeకి మారుతోంది…';
  }

  @override
  String commandModeChanged({required String mode}) {
    return 'మోడ్ $modeకి మారింది';
  }

  @override
  String get commandGenericFailure =>
      'చర్య పూర్తి కాలేదు. మళ్లీ ప్రయత్నించండి.';

  @override
  String get reasonLowRainWater => 'వర్షపు ట్యాంక్ తక్కువగా ఉంది';

  @override
  String get reasonSumpLow => 'సంప్ తక్కువగా ఉంది';

  @override
  String get reasonEstop => 'ఎమర్జెన్సీ స్టాప్ ఆన్‌లో ఉంది';

  @override
  String get reasonExpanderFault => 'కంట్రోల్ ఎక్స్‌పాండర్ లోపం';

  @override
  String get reasonDhtInvalid => 'గాలి సెన్సార్ అందుబాటులో లేదు';

  @override
  String get reasonSensorInvalid => 'నేల సెన్సార్ అందుబాటులో లేదు';

  @override
  String get reasonDeviceOffline => 'పరికరం ఆఫ్‌లైన్‌లో ఉంది';

  @override
  String get reasonCommandExpired => 'కమాండ్ గడువు ముగిసింది';

  @override
  String get reasonClockUnsynced => 'సమయం సింక్ కాలేదు';

  @override
  String get reasonAlreadyRunning => 'ఇప్పటికే నడుస్తోంది';

  @override
  String get reasonModeNotAllowed => 'ఈ మోడ్‌లో అనుమతి లేదు';

  @override
  String get reasonDurationExceedsLimit => 'మాన్యువల్ రన్‌కు చాలా ఎక్కువ';

  @override
  String get reasonInvalidParams => 'చెల్లని అభ్యర్థన';

  @override
  String get reasonCompletionTimeout => 'పరికరం పూర్తయినట్లు నిర్ధారించలేదు';

  @override
  String get reasonLivestockProtected =>
      'లైవ్ స్టాక్ కాన్ఫిగర్ చేసినప్పుడు నిలిపివేయబడింది';

  @override
  String get reasonDailyLimit => 'రోజువారీ పరిమితి చేరింది';

  @override
  String get reasonCooldown => 'కూల్‌డౌన్ జరుగుతోంది';

  @override
  String get reasonGeneric => 'ఏదో తప్పు జరిగింది';

  @override
  String get errOfflineTitle => 'మీరు ఆఫ్‌లైన్‌లో ఉన్నారు';

  @override
  String get errOfflineBody =>
      'మీ కనెక్షన్ తనిఖీ చేసి మళ్లీ ప్రయత్నించండి. సేవ్ చేసిన డేటా ఇంకా అందుబాటులో ఉంది.';

  @override
  String get errUnauthenticatedTitle => 'సెషన్ గడువు ముగిసింది';

  @override
  String get errUnauthenticatedBody => 'కొనసాగించడానికి మళ్లీ సైన్ ఇన్ చేయండి.';

  @override
  String get errForbiddenTitle => 'అనుమతి లేదు';

  @override
  String get errForbiddenBody => 'ఈ చర్యకు మీకు అనుమతి లేదు.';

  @override
  String get errNotFoundTitle => 'అందుబాటులో లేదు';

  @override
  String get errNotFoundBody =>
      'ఈ రికార్డ్ ఇప్పుడు అందుబాటులో లేదు. రిఫ్రెష్ చేసి మళ్లీ ప్రయత్నించండి.';

  @override
  String get errConflictTitle => 'ఏదో మారింది';

  @override
  String get errConflictBody =>
      'మీ చర్య పూర్తయ్యే ముందు డేటా మారింది. రిఫ్రెష్ చేసి మళ్లీ ప్రయత్నించండి.';

  @override
  String get errValidationTitle => 'వివరాలు తనిఖీ చేయండి';

  @override
  String get errValidationBody =>
      'కొన్ని విలువలు చెల్లవు. ఫారమ్ తనిఖీ చేసి మళ్లీ ప్రయత్నించండి.';

  @override
  String get errWaterTestRangeTitle => 'విలువ పరిధి దాటింది';

  @override
  String get errWaterTestRangeBody =>
      'పరీక్ష విలువలు తనిఖీ చేయండి: pH 0–14, అమ్మోనియా 0–8 ppm, నైట్రైట్ 0–5 ppm.';

  @override
  String get errDeviceOfflineTitle => 'పరికరం ఆఫ్‌లైన్‌లో ఉంది';

  @override
  String get errDeviceOfflineBody =>
      'పరికరం ఆఫ్‌లైన్‌లో ఉంది. తిరిగి కనెక్ట్ అయ్యే వరకు నియంత్రణలు అందుబాటులో లేవు.';

  @override
  String get errLivestockProtectedTitle => 'లైవ్ స్టాక్ కోసం నిలిపివేయబడింది';

  @override
  String get errLivestockProtectedBody =>
      'లైవ్ స్టాక్ కాన్ఫిగర్ చేసినప్పుడు ఈ చర్య నిలిపివేయబడింది.';

  @override
  String get errCommandExpiredTitle => 'కమాండ్ గడువు ముగిసింది';

  @override
  String get errCommandExpiredBody =>
      'పరికరానికి సమయానికి అభ్యర్థన అందలేదు. కనెక్షన్ తనిఖీ చేసి మళ్లీ ప్రయత్నించండి.';

  @override
  String get errRateLimitedTitle => 'చాలా ఎక్కువ అభ్యర్థనలు';

  @override
  String get errRateLimitedBody => 'కాసేపు ఆగి మళ్లీ ప్రయత్నించండి.';

  @override
  String get errInternalTitle => 'ఏదో తప్పు జరిగింది';

  @override
  String errInternalBody({required String code}) {
    return 'మళ్లీ ప్రయత్నించండి. ఇది పునరావృతమైతే కోడ్ $code తో సహాయాన్ని సంప్రదించండి.';
  }

  @override
  String get errEmailNotConfirmedTitle => 'ఇమెయిల్ నిర్ధారించబడలేదు';

  @override
  String get errEmailNotConfirmedBody =>
      'ఈ ఖాతా ఇమెయిల్ ఇంకా నిర్ధారించబడలేదు. సహాయం కోసం మీ ఫార్మ్ నిర్వాహకుడిని సంప్రదించండి.';

  @override
  String errDurationBody({required int max}) {
    return 'మాన్యువల్ నీరు ఇవ్వడం $max సెకన్లకు పరిమితం.';
  }

  @override
  String get errModeNotAllowedBody =>
      'పరికరం ప్రస్తుత మోడ్‌లో ఈ చర్య అనుమతించబడదు.';

  @override
  String get errAlreadyRunningBody =>
      'ఈ జోన్ లేదా యాక్చుయేటర్ ఇప్పటికే నడుస్తోంది.';

  @override
  String get errClockBody =>
      'కంట్రోలర్‌కు సమయం అందే వరకు షెడ్యూల్ నీటిపారుదల నిలిచి ఉంటుంది.';

  @override
  String get errReasonGenericBody =>
      'మళ్లీ ప్రయత్నించండి. ఇది పునరావృతమైతే పరికరంతో కనెక్షన్ తనిఖీ చేయండి.';

  @override
  String get errUnknownTitle => 'ఏదో తప్పు జరిగింది';

  @override
  String get errUnknownBody => 'దయచేసి మళ్లీ ప్రయత్నించండి.';

  @override
  String supportCodeLabel({required String code}) {
    return 'సహాయ కోడ్: $code';
  }

  @override
  String get alertsFilterAll => 'అన్నీ';

  @override
  String get alertsFilterOpen => 'తెరిచి ఉన్నవి';

  @override
  String get alertsFilterCritical => 'క్రిటికల్';

  @override
  String get alertsFilterWarning => 'హెచ్చరిక';

  @override
  String get alertsFilterResolved => 'పరిష్కరించబడినవి';

  @override
  String get alertsEmptyTitle => 'హెచ్చరికలు లేవు';

  @override
  String get alertsEmptyBody =>
      'మీ ఫార్మ్ స్థిరంగా ఉంది. కొత్త హెచ్చరికలు ఇక్కడ కనిపిస్తాయి.';

  @override
  String get alertStatusOpen => 'తెరిచి ఉంది';

  @override
  String get alertStatusAcknowledged => 'గుర్తించబడింది';

  @override
  String get alertStatusResolved => 'పరిష్కరించబడింది';

  @override
  String get alertSeverityCritical => 'క్రిటికల్';

  @override
  String get alertSeverityWarning => 'హెచ్చరిక';

  @override
  String get alertSeverityInfo => 'సమాచారం';

  @override
  String get alertDetailTitle => 'హెచ్చరిక వివరాలు';

  @override
  String alertOpenedAt({required String time}) {
    return '$time తెరిచింది';
  }

  @override
  String alertResolvedAt({required String time}) {
    return '$time పరిష్కారమైంది';
  }

  @override
  String get alertAcknowledgedByYou =>
      'మీరు గుర్తించారు · పరిస్థితి తగ్గే వరకు వేచి ఉంది';

  @override
  String get alertAcknowledgeButton => 'గుర్తించండి';

  @override
  String get alertAcknowledgedToast => 'హెచ్చరిక గుర్తించబడింది';

  @override
  String get alertWhatHappened => 'ఏం జరిగింది';

  @override
  String get alertWhatSystemDid => 'వ్యవస్థ ఏం చేసింది';

  @override
  String get alertWhatToDo => 'ఏం చేయాలి';

  @override
  String get alertContextTitle => 'వివరాలు';

  @override
  String alertContextZone({required int zone}) {
    return 'జోన్ $zone';
  }

  @override
  String alertContextValue({required String value}) {
    return 'కొలిచిన విలువ: $value';
  }

  @override
  String alertContextRange({required String min, required String max}) {
    return 'ఆశించిన పరిధి: $min–$max';
  }

  @override
  String alertContextLimit({required String max}) {
    return 'పరిమితి: $max';
  }

  @override
  String get alertCheckPowerWifi =>
      'కంట్రోల్ బాక్స్ వద్ద విద్యుత్ మరియు వై-ఫై తనిఖీ చేయండి.';

  @override
  String get alertViewWaterTest => 'నీటి పరీక్ష చూడండి';

  @override
  String get alertViewAlert => 'హెచ్చరిక చూడండి';

  @override
  String get alertGuidanceOnly =>
      'మార్గదర్శకం మాత్రమే — మీ స్థానిక ఎక్స్‌టెన్షన్ లేదా టెస్ట్-కిట్ సూచనలను పాటించండి.';

  @override
  String alertMoreAlerts({required int count}) {
    return '+$count మరిన్ని';
  }

  @override
  String get alertLowRainWaterTitle => 'వర్షపు ట్యాంక్ తక్కువగా ఉంది';

  @override
  String get alertLowRainWaterBody =>
      'పంప్ రక్షణ కోసం నీటిపారుదల నిలిపివేయబడింది. వర్షపు ట్యాంక్ నింపండి.';

  @override
  String get alertLowRainWaterSystemDid =>
      'మొత్తం నీటిపారుదల ఆపివేయబడింది మరియు ట్యాంక్ నిండే వరకు కొత్త నీటి అభ్యర్థనలు తిరస్కరించబడతాయి.';

  @override
  String get alertLowRainWaterWhatToDo =>
      'వర్షపు ట్యాంక్ నింపండి. ఫ్లోట్ 5 సెకన్ల పాటు OK చూపినప్పుడు నీటిపారుదల మళ్లీ ప్రారంభమవుతుంది.';

  @override
  String get alertSumpLowTitle => 'సంప్ తక్కువగా ఉంది';

  @override
  String get alertSumpLowBody =>
      'రిటర్న్ పంప్ రక్షణ కోసం అది ఆపివేయబడింది. ఆక్వాపోనిక్స్ సంప్ నీటి మట్టాన్ని తనిఖీ చేయండి.';

  @override
  String get alertSumpLowSystemDid =>
      'రిటర్న్ పంప్ పొడిగా నడవకుండా ఆపివేయబడింది.';

  @override
  String get alertSumpLowWhatToDo =>
      'ఆక్వాపోనిక్స్ సంప్ నీటి మట్టాన్ని తనిఖీ చేయండి. ఫ్లోట్ 5 సెకన్ల పాటు OK చూపినప్పుడు రిటర్న్ పంప్ మళ్లీ ప్రారంభమవుతుంది.';

  @override
  String get alertEstopTitle => 'ఎమర్జెన్సీ స్టాప్ ఆన్‌లో ఉంది';

  @override
  String get alertEstopBody =>
      'పంప్‌లు మరియు మిస్ట్ మేకర్ ఆగాయి. ఏరేటర్ ఆన్‌లో ఉంది. మళ్లీ ప్రారంభించే ముందు స్టాప్ విడుదల చేసి వ్యవస్థను తనిఖీ చేయండి.';

  @override
  String get alertEstopSystemDid =>
      'పంప్‌లు, మిస్ట్ మరియు రిటర్న్ పంప్ ఆగాయి. ఏరేటర్ ఆన్‌లోనే ఉంటుంది.';

  @override
  String get alertEstopWhatToDo =>
      'ఎమర్జెన్సీ స్టాప్ విడుదల చేసి మళ్లీ ప్రారంభించే ముందు వ్యవస్థను తనిఖీ చేయండి.';

  @override
  String get alertDeviceOfflineTitle => 'పరికరం ఆఫ్‌లైన్‌లో ఉంది';

  @override
  String get alertDeviceOfflineBody =>
      'కంట్రోల్ బాక్స్ వద్ద విద్యుత్ మరియు వై-ఫై తనిఖీ చేయండి. తిరిగి కనెక్ట్ అయ్యే వరకు లైవ్ నియంత్రణలు అందుబాటులో లేవు.';

  @override
  String get alertDeviceOfflineSystemDid =>
      'కంట్రోలర్ తిరిగి కనెక్ట్ అయ్యే వరకు లైవ్ నియంత్రణలు నిలిపివేయబడ్డాయి.';

  @override
  String get alertDeviceOfflineWhatToDo =>
      'కంట్రోల్ బాక్స్ వద్ద విద్యుత్ మరియు వై-ఫై తనిఖీ చేయండి.';

  @override
  String get alertSoilSensorFaultTitle => 'నేల సెన్సార్ అందుబాటులో లేదు';

  @override
  String alertSoilSensorFaultBody({required int zone}) {
    return 'జోన్ $zone తేమ రీడింగ్ చెల్లదు. ఈ జోన్ స్వయంచాలక నీటిపారుదల నిలిచింది.';
  }

  @override
  String get alertSoilSensorFaultBodyAny =>
      'ఒకటి లేదా అంతకంటే ఎక్కువ జోన్‌ల తేమ రీడింగ్‌లు చెల్లవు. ఆ జోన్‌ల స్వయంచాలక నీటిపారుదల నిలిచింది.';

  @override
  String get alertSoilSensorFaultSystemDid =>
      'ప్రభావిత జోన్ స్వయంచాలక నీటిపారుదల నిలిచింది. మాన్యువల్ నీరు ఇవ్వడం ఇప్పటికీ అనుమతించబడింది.';

  @override
  String get alertSoilSensorFaultWhatToDo =>
      'నేల ప్రోబ్ కనెక్షన్ తనిఖీ చేయండి. సెన్సార్ మళ్లీ చెల్లుబాటు అయినప్పుడు రీడింగ్‌లు తిరిగి వస్తాయి.';

  @override
  String get alertDhtFaultTitle => 'గాలి సెన్సార్ అందుబాటులో లేదు';

  @override
  String get alertDhtFaultBody =>
      'గాలి ఉష్ణోగ్రత మరియు తేమ చదవలేము కాబట్టి మిస్ట్ ఆటోమేషన్ నిలిచింది.';

  @override
  String get alertDhtFaultSystemDid => 'మిస్ట్ ఆటోమేషన్ నిలిపివేయబడింది.';

  @override
  String get alertDhtFaultWhatToDo =>
      'కంట్రోల్ బాక్స్‌లో గాలి సెన్సార్ కనెక్షన్ తనిఖీ చేయండి.';

  @override
  String get alertTankTempHighTitle => 'ఫిష్ ట్యాంక్ చాలా వేడిగా ఉంది';

  @override
  String alertTankTempHighBody({required String value, required String max}) {
    return 'ట్యాంక్ $value °C ఉంది — మీ $max °C పరిధి కంటే ఎక్కువ. నీడ మరియు ఏరేషన్ తనిఖీ చేయండి.';
  }

  @override
  String get alertTankTempLowTitle => 'ఫిష్ ట్యాంక్ చాలా చల్లగా ఉంది';

  @override
  String alertTankTempLowBody({required String value, required String min}) {
    return 'ట్యాంక్ $value °C ఉంది — మీ $min °C పరిధి కంటే తక్కువ. మీ చేపల పరిధిని తనిఖీ చేయండి.';
  }

  @override
  String get alertTankTempSystemDid =>
      'హెచ్చరిక జారీ చేయబడింది. స్వయంచాలక వేడి చేయడం లేదా చల్లబరచడం లేదు.';

  @override
  String get alertTankTempWhatToDo =>
      'నీడ, ఏరేషన్ మరియు మీ చేపలకు సురక్షిత ఉష్ణోగ్రత పరిధిని తనిఖీ చేయండి.';

  @override
  String get alertTankTempSensorFaultTitle =>
      'ఫిష్ ట్యాంక్ సెన్సార్ అందుబాటులో లేదు';

  @override
  String get alertTankTempSensorFaultBody =>
      'ట్యాంక్ ఉష్ణోగ్రత చదవలేము. ఉష్ణోగ్రత హెచ్చరికలు నిలిపివేయబడ్డాయి.';

  @override
  String get alertTankTempSensorFaultSystemDid =>
      'ఉష్ణోగ్రత హెచ్చరికలు నిలిపివేయబడ్డాయి.';

  @override
  String get alertTankTempSensorFaultWhatToDo =>
      'ట్యాంక్ ఉష్ణోగ్రత సెన్సార్ కనెక్షన్ తనిఖీ చేయండి.';

  @override
  String get alertIoExpanderFaultTitle => 'కంట్రోల్ ఎక్స్‌పాండర్ లోపం';

  @override
  String get alertIoExpanderFaultBody =>
      'రిటర్న్ పంప్ నియంత్రణ అందుబాటులో లేదు. ఏరేటర్ ఫెయిల్-సేఫ్‌గా ఆన్‌లోనే ఉంటుంది. కంట్రోల్ బాక్స్ వైరింగ్ తనిఖీ చేయండి.';

  @override
  String get alertIoExpanderFaultSystemDid =>
      'అన్ని పంప్‌లు మరియు మిస్ట్ నిరోధించబడ్డాయి. ఏరేటర్ తన ఫెయిల్-సేఫ్ వైరింగ్ ద్వారా ఆన్‌లోనే ఉంటుంది.';

  @override
  String get alertIoExpanderFaultWhatToDo =>
      'కంట్రోల్ బాక్స్ వైరింగ్ మరియు I²C ఎక్స్‌పాండర్ కనెక్షన్ తనిఖీ చేయండి.';

  @override
  String get alertClockUnsyncedTitle => 'సమయం సింక్ కాలేదు';

  @override
  String get alertClockUnsyncedBody =>
      'కంట్రోలర్‌కు సమయం అందే వరకు షెడ్యూల్ నీటిపారుదల నిలిచి ఉంది.';

  @override
  String get alertClockUnsyncedSystemDid =>
      'షెడ్యూల్ నీటిపారుదల నిలిచింది మరియు కమాండ్‌లు తిరస్కరించబడుతున్నాయి.';

  @override
  String get alertClockUnsyncedWhatToDo =>
      'సమయం అందేలా కంట్రోలర్ నెట్‌వర్క్ కనెక్షన్ తనిఖీ చేయండి.';

  @override
  String get alertWaterPhTitle => 'pH మీ పరిధి వెలుపల ఉంది';

  @override
  String alertWaterPhBody({
    required String value,
    required String min,
    required String max,
  }) {
    return 'కొలిచినది $value — మీ పరిధి $min–$max. మీ టెస్ట్ కిట్ మరియు స్థానిక మార్గదర్శకాలతో తనిఖీ చేయండి.';
  }

  @override
  String get alertWaterAmmoniaTitle => 'అమ్మోనియా మీ పరిధి వెలుపల ఉంది';

  @override
  String alertWaterAmmoniaBody({required String value, required String max}) {
    return 'కొలిచినది $value ppm — మీ పరిమితి $max ppm. చేపలు వేయడానికి ముందు స్థానిక ఎక్స్‌టెన్షన్ మార్గదర్శకాలు పాటించండి.';
  }

  @override
  String get alertWaterNitriteTitle => 'నైట్రైట్ మీ పరిధి వెలుపల ఉంది';

  @override
  String alertWaterNitriteBody({required String value, required String max}) {
    return 'కొలిచినది $value ppm — మీ పరిమితి $max ppm. చేపలు వేయడానికి ముందు స్థానిక ఎక్స్‌టెన్షన్ మార్గదర్శకాలు పాటించండి.';
  }

  @override
  String get alertWaterSystemDid =>
      'ఈ పరీక్షతో నీటి నాణ్యత హెచ్చరిక నమోదు చేయబడింది. ఫిష్ ట్యాంక్‌కు ఏ నీరూ జోడించబడలేదు.';

  @override
  String get alertUnknownTitle => 'హెచ్చరిక';

  @override
  String get alertUnknownBody =>
      'మీ ఫార్మ్ కోసం హెచ్చరిక వచ్చింది. వివరాల కోసం దీన్ని తెరవండి.';

  @override
  String get alertUnknownSystemDid => 'హెచ్చరిక నమోదు చేయబడింది.';

  @override
  String get alertUnknownWhatToDo =>
      'ఫార్మ్ స్థితిని తనిఖీ చేసి మళ్లీ ప్రయత్నించండి.';

  @override
  String get waterTitle => 'నీరు';

  @override
  String get waterModelFishBadge => 'మోడల్ చేపలు';

  @override
  String get waterSafetyRainNotFishReady =>
      'వర్షపు నీరు చేపలకు సిద్ధంగా లేదు. చేపలతో ఉపయోగించే ముందు పరీక్షించండి. ఈ యాప్ ఫిష్ ట్యాంక్‌ను ఆటోమేటిక్‌గా నింపదు.';

  @override
  String get waterSourcesTitle => 'నీటి వనరులు & ఫిష్ లూప్';

  @override
  String get waterRainTank => 'వర్షపు ట్యాంక్';

  @override
  String get waterFishTankTemp => 'ఫిష్ ట్యాంక్ ఉష్ణోగ్రత';

  @override
  String waterFishTempWithin({
    required String tempC,
    required String min,
    required String max,
  }) {
    return '$tempC °C · $min–$max °C పరిధిలో';
  }

  @override
  String waterFishTempAbove({
    required String tempC,
    required String min,
    required String max,
  }) {
    return '$tempC °C · $min–$max °C కంటే ఎక్కువ';
  }

  @override
  String waterFishTempBelow({
    required String tempC,
    required String min,
    required String max,
  }) {
    return '$tempC °C · $min–$max °C కంటే తక్కువ';
  }

  @override
  String get waterFishTempUnavailable => 'ఉష్ణోగ్రత అందుబాటులో లేదు';

  @override
  String get waterFishBandHelper =>
      'మోడల్ చేపలకు సూచనాత్మకం — మీ జాతికి పరిధిని సెట్ చేయండి.';

  @override
  String get waterSump => 'సంప్';

  @override
  String get waterEstop => 'ఎమర్జెన్సీ స్టాప్';

  @override
  String get waterReturnPump => 'రిటర్న్ పంప్';

  @override
  String get waterAerator => 'ఏరేటర్';

  @override
  String get waterStatusOk => 'సరే';

  @override
  String get waterStatusLow => 'తక్కువ';

  @override
  String get waterStatusEngaged => 'ఆన్‌లో ఉంది';

  @override
  String get waterStatusOn => 'ఆన్';

  @override
  String get waterStatusOff => 'ఆఫ్';

  @override
  String get waterStatusPaused => 'నిర్వహణ కోసం నిలిపివేయబడింది';

  @override
  String get waterStatusUnavailable => 'అందుబాటులో లేదు';

  @override
  String get waterQualityTitle => 'నీటి నాణ్యత';

  @override
  String get waterLatestTestTitle => 'తాజా పరీక్ష';

  @override
  String get waterNoTestsTitle => 'ఇంకా నీటి పరీక్షలు లేవు';

  @override
  String get waterNoTestsBody =>
      'రికార్డ్ ప్రారంభించడానికి మీ మొదటి పరీక్షను నమోదు చేయండి.';

  @override
  String get waterRecentTestsTitle => 'ఇటీవలి పరీక్షలు';

  @override
  String get waterTestSaved => 'నీటి పరీక్ష సేవ్ అయింది.';

  @override
  String get waterSaveOffline =>
      'నీటి పరీక్ష సేవ్ చేయడానికి ఇంటర్నెట్‌కు కనెక్ట్ అవ్వండి.';

  @override
  String get waterGuidanceTitle => 'ఏం చేయాలి';

  @override
  String get waterGuidanceOnly =>
      'మార్గదర్శకం మాత్రమే — మీ స్థానిక ఎక్స్‌టెన్షన్ లేదా టెస్ట్-కిట్ సూచనలను పాటించండి.';

  @override
  String get waterTestDemoSeeded => 'డెమో — సీడ్ చేసినది';

  @override
  String get waterLogTestAction => 'నీటి పరీక్ష నమోదు చేయండి';

  @override
  String waterRangePh({required String min, required String max}) {
    return 'మీ పరిధి: $min–$max';
  }

  @override
  String waterRangeMax({required String max}) {
    return 'మీ పరిమితి: $max లేదా తక్కువ';
  }

  @override
  String get waterTestDetailTitle => 'నీటి పరీక్ష';

  @override
  String get waterTestDetailsTitle => 'పరీక్ష వివరాలు';

  @override
  String get waterTestRecordedAt => 'నమోదు చేయబడింది';

  @override
  String get waterTestYourRange => 'మీ పరిధి';

  @override
  String get waterTestPh => 'pH';

  @override
  String get waterTestAmmonia => 'అమ్మోనియా';

  @override
  String get waterTestNitrite => 'నైట్రైట్';

  @override
  String get waterTestTemp => 'ఉష్ణోగ్రత';

  @override
  String get waterTestWithinRange => 'పరిధిలో ఉంది';

  @override
  String get waterTestAboveRange => 'మీ పరిధి కంటే ఎక్కువ';

  @override
  String get waterTestBelowRange => 'మీ పరిధి కంటే తక్కువ';

  @override
  String get waterTestOutOfRange => 'పరిధి దాటింది';

  @override
  String get waterGuidancePh =>
      'pH 6.5–8.5 నుండి బయట ఉంది. మళ్లీ పరీక్షించి స్థానిక ఎక్స్‌టెన్షన్ లేదా టెస్ట్-కిట్ సూచనలను పాటించండి.';

  @override
  String get waterGuidanceAmmonia =>
      'అమ్మోనియా 0.25 ppm కంటే ఎక్కువ. చేపలను వేయడానికి ముందు స్థానిక ఎక్స్‌టెన్షన్ మార్గదర్శకాలు పాటించండి.';

  @override
  String get waterGuidanceNitrite =>
      'నైట్రైట్ 0.25 ppm కంటే ఎక్కువ. చేపలను వేయడానికి ముందు స్థానిక ఎక్స్‌టెన్షన్ మార్గదర్శకాలు పాటించండి.';

  @override
  String get waterTestNotFound => 'ఈ నీటి పరీక్ష ఇప్పుడు అందుబాటులో లేదు.';

  @override
  String get logTestTitle => 'నీటి పరీక్ష నమోదు చేయండి';

  @override
  String get logTestDateTime => 'తేదీ & సమయం';

  @override
  String get logTestDateTimeHelper => 'గత 7 రోజుల్లో మరియు భవిష్యత్తులో కాదు.';

  @override
  String get logTestDateTimeError =>
      'గత 7 రోజుల్లో, భవిష్యత్తులో కాని సమయాన్ని ఎంచుకోండి.';

  @override
  String get logTestPickDateTime => 'తేదీ మరియు సమయం ఎంచుకోండి';

  @override
  String get logTestPhLabel => 'pH';

  @override
  String get logTestAmmoniaLabel => 'అమ్మోనియా (ppm)';

  @override
  String get logTestNitriteLabel => 'నైట్రైట్ (ppm)';

  @override
  String get logTestTempLabel => 'ఉష్ణోగ్రత (°C, ఐచ్ఛికం)';

  @override
  String get logTestTempHelper => 'ఐచ్ఛికం. అనుమతించిన పరిధి: 0–45 °C.';

  @override
  String get logTestNotesLabel => 'గమనికలు (ఐచ్ఛికం)';

  @override
  String get logTestNotesHelper => '500 అక్షరాల వరకు.';

  @override
  String get logTestRequired => 'ఈ ఫీల్డ్ అవసరం.';

  @override
  String get logTestInvalidNumber => 'సంఖ్యను నమోదు చేయండి.';

  @override
  String logTestRangeError({required String min, required String max}) {
    return '$min మరియు $max మధ్య విలువ నమోదు చేయండి.';
  }

  @override
  String get logTestOutOfRangeAbove =>
      'ఇది మీ పరిధి కంటే ఎక్కువగా గుర్తించబడుతుంది.';

  @override
  String get logTestOutOfRangeBelow =>
      'ఇది మీ పరిధి కంటే తక్కువగా గుర్తించబడుతుంది.';

  @override
  String get logTestSaveButton => 'పరీక్ష సేవ్ చేయండి';

  @override
  String get logTestSaving => 'సేవ్ అవుతోంది…';

  @override
  String get logTestNotesTooLong => 'గమనికలు 500 అక్షరాలు లేదా తక్కువ ఉండాలి.';

  @override
  String get insightsTitle => 'ఇన్‌సైట్స్';

  @override
  String get trialListTitle => 'నీటి ట్రయల్';

  @override
  String get trialStatusRunning => 'నడుస్తోంది';

  @override
  String get trialStatusCompleted => 'పూర్తయింది';

  @override
  String get trialStatusDraft => 'డ్రాఫ్ట్';

  @override
  String trialContextDays({required int historyDays}) {
    return '$historyDays రోజులు + ఈరోజు';
  }

  @override
  String get trialSeededChip => 'డెమో — సీడ్ చరిత్ర';

  @override
  String get trialDetailTitle => 'ట్రయల్';

  @override
  String get trialCardOpen => 'ట్రయల్ తెరవండి';

  @override
  String get trialArmFixed => 'ఫిక్స్‌డ్-టైమ్';

  @override
  String get trialArmSensor => 'సెన్సార్-ఆధారిత';

  @override
  String get trialScheduleTitle => 'షెడ్యూల్';

  @override
  String trialScheduleValue({required int durationS, required String times}) {
    return '$times వద్ద $durationS సెకన్లు';
  }

  @override
  String get trialThresholdsTitle => 'థ్రెషోల్డ్‌లు';

  @override
  String trialThresholdsValue({required int onBelow, required int offAbove}) {
    return '$onBelow% / $offAbove%';
  }

  @override
  String get trialFlowLabel => 'ప్రవాహం';

  @override
  String trialFlowValue({required String lpm}) {
    return '$lpm L/min';
  }

  @override
  String get trialFlowNotCalibrated => 'కాలిబ్రేట్ చేయలేదు';

  @override
  String get trialRuntimeLabel => 'మొత్తం రన్‌టైమ్';

  @override
  String get trialEstimatedLitres => 'అంచనా లీటర్లు';

  @override
  String get trialHistoryLabel => 'సీడ్ చరిత్ర';

  @override
  String get trialTodayLive => 'ఈరోజు లైవ్';

  @override
  String get trialTodayTitle => 'ఈరోజు రన్‌టైమ్';

  @override
  String get trialTodaySeededNote =>
      'ఈరోజు రన్‌టైమ్ సీడ్ విలువలను ఉపయోగిస్తుంది.';

  @override
  String get trialStartDateLabel => 'ప్రారంభ తేదీ';

  @override
  String get trialEndDateLabel => 'ముగింపు తేదీ';

  @override
  String trialDeltaLess({required String litres}) {
    return 'సెన్సార్ ఆర్మ్ ఇప్పటివరకు $litres L తక్కువ వాడింది (అంచనా)';
  }

  @override
  String trialDeltaMore({required String litres}) {
    return 'సెన్సార్ ఆర్మ్ ఇప్పటివరకు $litres L ఎక్కువ వాడింది (అంచనా)';
  }

  @override
  String get trialDeltaSame =>
      'రెండు ఆర్మ్‌లు ఇప్పటివరకు దాదాపు సమానంగా వాడాయి (అంచనా)';

  @override
  String get trialDeltaUnavailable =>
      'లీటర్ల పోలిక కోసం ప్రవాహ కాలిబ్రేషన్ జోడించండి.';

  @override
  String get trialMethodNote =>
      'అంచనా నీరు = పంప్ నడిచిన సమయం × కొలిచిన ప్రవాహ రేటు (L/min). ఈ చిన్న ట్రయల్ రెండు చిన్న బెడ్‌లను పోలుస్తుంది; ఇది దిగుబడి తేడాలను నిరూపించదు.';

  @override
  String get trialLimitationsTitle => 'పరిమితులు';

  @override
  String get trialLimitationsBody =>
      'చిన్న నమూనా, ఒక సైట్, వాతావరణ మార్పులు, రన్‌టైమ్ ఆధారిత అంచనా. ఇది దిగుబడి సలహా కాదు.';

  @override
  String get trialNoTrialTitle => 'ఇంకా ట్రయల్ లేదు';

  @override
  String get trialNoTrialBody =>
      'ఈ ఫార్మ్ కోసం ట్రయల్ ఏర్పాటు చేసినప్పుడు అది ఇక్కడ కనిపిస్తుంది.';

  @override
  String get moreTitle => 'మరిన్ని';

  @override
  String get roleLabel => 'పాత్ర';

  @override
  String get roleOwner => 'యజమాని';

  @override
  String get roleOperator => 'ఆపరేటర్';

  @override
  String get roleViewer => 'వీక్షకుడు';

  @override
  String get moreDeviceInfo => 'పరికర సమాచారం';

  @override
  String get moreDeviceInfoSubtitle => 'కంట్రోలర్, ఫర్మ్‌వేర్ మరియు కనెక్షన్';

  @override
  String get moreAutomations => 'ఆటోమేషన్‌లు';

  @override
  String get moreAutomationsSubtitle =>
      'థ్రెషోల్డ్‌లు మరియు పరిమితులు (చదవడానికి మాత్రమే)';

  @override
  String get moreLanguage => 'భాష';

  @override
  String get moreLanguageSubtitle => 'యాప్ భాష';

  @override
  String get moreAppearance => 'రూపం';

  @override
  String get moreAppearanceSubtitle => 'లైట్ లేదా డార్క్ థీమ్';

  @override
  String get moreHelpSafety => 'సహాయం & భద్రత';

  @override
  String get moreHelpSafetySubtitle =>
      'భద్రతా గమనికలు మరియు నీరు ఎలా పనిచేస్తుంది';

  @override
  String get moreAbout => 'యాప్ గురించి';

  @override
  String get moreAboutSubtitle => 'యాప్ వెర్షన్ మరియు వాతావరణం';

  @override
  String get moreSignOut => 'సైన్ అవుట్';

  @override
  String moreDemoFooter({
    required String version,
    required String environment,
  }) {
    return 'వెర్షన్ $version · $environment';
  }

  @override
  String get moreEnvironmentDemo => 'డెమో వాతావరణం';

  @override
  String get appearanceTitle => 'రూపం';

  @override
  String get appearanceSystem => 'పరికర సెట్టింగ్ వాడండి';

  @override
  String get appearanceLight => 'లైట్';

  @override
  String get appearanceDark => 'డార్క్';

  @override
  String get signOutConfirmTitle => 'Farm Loop నుండి సైన్ అవుట్ చేయాలా?';

  @override
  String get signOutConfirmBody =>
      'ఈ ఫోన్‌లో క్యాష్ చేసిన ఫార్మ్ డేటా తొలగించబడుతుంది. మీరు మళ్లీ సైన్ ఇన్ చేయాలి.';

  @override
  String get signOutConfirmButton => 'సైన్ అవుట్';

  @override
  String get signOutStayButton => 'సైన్ ఇన్‌లో ఉండండి';

  @override
  String get deviceInfoTitle => 'పరికర సమాచారం';

  @override
  String get deviceInfoName => 'పరికర పేరు';

  @override
  String get deviceInfoId => 'పరికర ID';

  @override
  String get deviceInfoHardwareRev => 'హార్డ్‌వేర్ రివిజన్';

  @override
  String get deviceInfoFirmware => 'ఫర్మ్‌వేర్';

  @override
  String get deviceInfoSource => 'డేటా మూలం';

  @override
  String get deviceInfoConnection => 'కనెక్షన్';

  @override
  String get deviceInfoOnline => 'ఆన్‌లైన్';

  @override
  String get deviceInfoOffline => 'ఆఫ్‌లైన్';

  @override
  String get deviceInfoLastSeen => 'చివరిసారి కనిపించింది';

  @override
  String get deviceInfoSignal => 'వై-ఫై సిగ్నల్';

  @override
  String deviceInfoSignalValue({required int dbm}) {
    return '$dbm dBm';
  }

  @override
  String get deviceInfoNotReported => 'నివేదించబడలేదు';

  @override
  String get deviceInfoConfigVersion => 'వర్తించిన కాన్ఫిగ్ వెర్షన్';

  @override
  String get deviceInfoConfigHash => 'వర్తించిన కాన్ఫిగ్ హాష్';

  @override
  String get deviceInfoLatestConfigVersion => 'తాజా కాన్ఫిగ్ వెర్షన్';

  @override
  String get deviceInfoConfigApplied => 'వర్తించింది';

  @override
  String get deviceInfoConfigPending => 'పరికరం కోసం వేచి ఉంది';

  @override
  String get deviceInfoReadOnlyNote =>
      'ఈ రిలీజ్‌లో ఈ సమాచారం చదవడానికి మాత్రమే.';

  @override
  String get deviceInfoNoDevice => 'ఇంకా పరికర సమాచారం అందుబాటులో లేదు.';

  @override
  String get automationsTitle => 'ఆటోమేషన్‌లు';

  @override
  String get automationsNote =>
      'ఎడిటింగ్ పైలట్ రిలీజ్‌లో వస్తోంది. పరికరం ఈ నియమాలను స్థానికంగా నడుపుతోంది.';

  @override
  String get automationsIrrigationTitle => 'నీటిపారుదల';

  @override
  String get automationsIrrigationExplain =>
      'నేల తేమ ప్రారంభ స్థాయి కంటే తగ్గినప్పుడు జోన్‌లకు ఆటోమేటిక్‌గా నీరు అందుతుంది మరియు ఆపే స్థాయిలో ఆగుతుంది.';

  @override
  String get automationsMistTitle => 'మిస్ట్';

  @override
  String get automationsMistExplain =>
      'గాలి తేమ తక్కువగా ఉన్నప్పుడు మిస్ట్ నడుస్తుంది. గాలి సెన్సార్ పనిచేయకపోతే ఆగుతుంది.';

  @override
  String get automationsAquaponicsTitle => 'ఆక్వాపోనిక్స్';

  @override
  String get automationsAquaponicsExplain =>
      'రిటర్న్ పంప్ మరియు ఏరేటర్ ఫిష్ లూప్‌ను నడుపుతాయి. విద్యుత్ లేదా నియంత్రణ విఫలమైతే ఏరేటర్ ఆన్‌లో ఉండేలా వైర్ చేయబడింది.';

  @override
  String get automationsTankTempTitle => 'ఫిష్ ట్యాంక్ ఉష్ణోగ్రత';

  @override
  String get automationsTankTempExplain =>
      'ఉష్ణోగ్రత కేవలం హెచ్చరికల కోసం పర్యవేక్షించబడుతుంది. స్వయంచాలక వేడి చేయడం లేదా చల్లబరచడం లేదు.';

  @override
  String get automationsSamplingTitle => 'నమూనా';

  @override
  String get automationsSamplingExplain =>
      'కంట్రోలర్ సెన్సార్‌లను ఎంత తరచుగా చదువుతుంది మరియు తన స్థితిని ఎంత తరచుగా ప్రచురిస్తుంది.';

  @override
  String get automationsSafetyTitle => 'భద్రత';

  @override
  String get automationsSafetyExplain =>
      'ఏదైనా కమాండ్ నడవడానికి ముందు కంట్రోలర్‌లో వర్తించే భద్రతా పరిమితులు.';

  @override
  String automationsManualMax({required int seconds}) {
    return 'మాన్యువల్ రన్ గరిష్ఠం: $seconds సెకన్లు';
  }

  @override
  String automationsZoneRule({
    required int zone,
    required int onBelow,
    required int offAbove,
  }) {
    return 'జోన్ $zone: $onBelow% కంటే తక్కువైతే నీరు, $offAbove% వద్ద ఆపండి';
  }

  @override
  String automationsLimits({
    required int maxRunS,
    required int cooldownS,
    required int dailyS,
  }) {
    return 'ప్రతి రన్ గరిష్ఠం $maxRunS సెకన్లు · కూల్‌డౌన్ $cooldownS సెకన్లు · రోజువారీ పరిమితి $dailyS సెకన్లు';
  }

  @override
  String automationsCalibration({required int dry, required int wet}) {
    return 'కాలిబ్రేషన్: పొడి $dry · తడి $wet (ముడి)';
  }

  @override
  String automationsMistRule({required int onBelow, required int offAbove}) {
    return 'తేమ $onBelow% కంటే తక్కువైతే మిస్ట్, $offAbove% కంటే ఎక్కువైతే ఆపండి';
  }

  @override
  String automationsMistManualMax({required int seconds}) {
    return 'మాన్యువల్ మిస్ట్ గరిష్ఠం: $seconds సెకన్లు';
  }

  @override
  String get automationsReturnPumpModeOn =>
      'రిటర్న్ పంప్: ఎప్పుడూ ఆన్, సంప్ ఫ్లోట్ ద్వారా రక్షణ';

  @override
  String automationsAeratorPauseMax({required int seconds}) {
    return 'ఏరేటర్ విరామం గరిష్ఠం: $seconds సెకన్లు (నిర్వహణ మాత్రమే)';
  }

  @override
  String automationsReturnPauseMax({required int seconds}) {
    return 'రిటర్న్ పంప్ విరామం గరిష్ఠం: $seconds సెకన్లు (నిర్వహణ మాత్రమే)';
  }

  @override
  String automationsTankTempRange({required String min, required String max}) {
    return 'సురక్షిత పరిధి: $min–$max °C';
  }

  @override
  String automationsTankTempOffset({required String offset}) {
    return 'సెన్సార్ ఆఫ్‌సెట్: $offset °C';
  }

  @override
  String automationsSamplingSensors({required int ms}) {
    return 'సెన్సార్లు ప్రతి $ms ms';
  }

  @override
  String automationsSamplingTemp({required int ms}) {
    return 'ట్యాంక్ ఉష్ణోగ్రత ప్రతి $ms ms';
  }

  @override
  String automationsSamplingPublish({required int s}) {
    return 'స్థితి ప్రతి $s సెకన్లకు ప్రచురించబడుతుంది';
  }

  @override
  String automationsSamplingRetain({required int s}) {
    return 'స్థితి ప్రతి $s సెకన్లకు నిల్వ ఉంచబడుతుంది';
  }

  @override
  String automationsSafetyTtl({required int s}) {
    return 'కమాండ్‌లు $s సెకన్ల తర్వాత గడువు ముగుస్తాయి';
  }

  @override
  String automationsSafetyFloat({required int ms}) {
    return 'తక్కువ నీటి డీబౌన్స్: $ms ms';
  }

  @override
  String automationsSafetyEstop({required int ms}) {
    return 'ఎమర్జెన్సీ స్టాప్ డీబౌన్స్: $ms ms';
  }

  @override
  String get automationsUnavailable =>
      'ఆటోమేషన్ సెట్టింగ్‌లు ఇంకా అందుబాటులో లేవు.';

  @override
  String get languageTitle => 'భాష';

  @override
  String get languageHelper => 'మరిన్ని భాషలు తర్వాత వస్తాయి.';

  @override
  String languageChanged({required String language}) {
    return 'భాష $languageకి మారింది';
  }

  @override
  String get helpTitle => 'సహాయం & భద్రత';

  @override
  String get helpRainTitle => 'వర్షపు నీరు చేపలకు సిద్ధంగా లేదు';

  @override
  String get helpRainBody =>
      'వర్షపు నీరు పైకప్పు నుండి సేకరించి వర్షపు ట్యాంక్‌లో నిల్వ చేయబడుతుంది. చేపలతో ఉపయోగించే ముందు పరీక్షించండి. యాప్ ఫిష్ ట్యాంక్‌ను ఎప్పుడూ ఆటోమేటిక్‌గా నింపదు.';

  @override
  String get helpModelFishTitle => 'మోడల్ చేపలు మాత్రమే';

  @override
  String get helpModelFishBody =>
      'ఈ ఫార్మ్ మోడల్ చేపల కోసం సెటప్ చేయబడింది. ఏరేషన్ పర్యవేక్షణ, బ్యాకప్ పవర్ మరియు కొత్త ఎమర్జెన్సీ స్టాప్ సిద్ధమయ్యే వరకు సజీవ చేపలు వేయకండి.';

  @override
  String get helpEstimatedTitle => 'అంచనా నీటి వినియోగం';

  @override
  String get helpEstimatedBody =>
      'నీటి వినియోగం పంప్ నడిచిన సమయం × కొలిచిన ప్రవాహ రేటు (L/min) నుండి అంచనా వేయబడుతుంది. ఇది ఫ్లో-మీటర్ కొలత కాదు.';

  @override
  String get helpEstopTitle => 'ఎమర్జెన్సీ స్టాప్ మరియు విద్యుత్ అంతరాయం';

  @override
  String get helpEstopBody =>
      'ఎమర్జెన్సీ స్టాప్ పంప్‌లు, మిస్ట్ మరియు రిటర్న్ పంప్‌ను ఆపుతుంది. ఏరేటర్ ఆన్‌లోనే ఉంటుంది. కంట్రోలర్‌కు విద్యుత్ లేదా కనెక్షన్ పోయినప్పటికీ తన భద్రతా నియమాలు మరియు ఆటోమేషన్‌ను స్థానికంగా నడుపుతూనే ఉంటుంది.';

  @override
  String get helpOfflineTitle => 'మీరు ఆఫ్‌లైన్‌లో ఉన్నప్పుడు';

  @override
  String get helpOfflineBody =>
      'మీరు చివరిగా సేవ్ చేసిన డేటాను చూడవచ్చు, కానీ పంప్ నియంత్రణలు మరియు నీటి పరీక్షలను సేవ్ చేయడానికి కనెక్షన్ కావాలి. కమాండ్‌లు ఎప్పుడూ తర్వాత కోసం క్యూలో ఉంచబడవు.';

  @override
  String get helpIrrigationTitle => 'స్వయంచాలక నీటిపారుదల ఎలా పనిచేస్తుంది';

  @override
  String get helpIrrigationBody =>
      'నేల తేమ ప్రారంభ స్థాయి కంటే తగ్గినప్పుడు కంట్రోలర్ జోన్‌కు నీరు ఇస్తుంది మరియు ఆపే స్థాయిలో ఆపుతుంది. వర్షపు నీరు తక్కువ, ఎమర్జెన్సీ స్టాప్ ఆన్ లేదా నియంత్రణ లోపం నీటిపారుదలను నిరోధిస్తుంది.';

  @override
  String get aboutTitle => 'Farm Loop గురించి';

  @override
  String get aboutDescription =>
      'Farm Loop మీ పొలంలో నీరు, నేల మరియు చేపలను గమనించడంలో సహాయం చేస్తుంది, అవసరమైనప్పుడు మాత్రమే నీరు ఇస్తుంది.';

  @override
  String get aboutVersionLabel => 'వెర్షన్';

  @override
  String get aboutEnvironmentLabel => 'వాతావరణం';

  @override
  String get aboutH0Note =>
      'ఇది H0 24-గంటల వర్టికల్ స్లైస్ — డెమో బిల్డ్, పూర్తి వాణిజ్య ఉత్పత్తి కాదు.';

  @override
  String get aboutFontsNote =>
      'ఫాంట్‌లు: Manrope, Inter, Noto Sans Devanagari మరియు Noto Sans Telugu (SIL Open Font License).';
}
