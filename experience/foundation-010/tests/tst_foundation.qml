import QtQuick
import QtTest
import "../stage/experience/design-system" as Design
import "../stage/experience/shell" as Shell
Item {
    width:360; height:740
    Design.Tokens { id:tokens }
    Shell.FoundationSettings { id:settings; width:360;height:640; tokens:tokens; reducedTransparency:false }
    SignalSpy { id:lockSpy; target:settings; signalName:"lockRequested" }
    TestCase {
    name:"FoundationExperience"; when:windowShown
    function test_navigation() { settings.navigate("Display"); compare(settings.section,"Display"); verify(settings.back()); compare(settings.section,""); verify(!settings.back()) }
    function test_reduced_motion() { tokens.reduceMotion=true; settings.navigate("Accessibility"); compare(settings.section,"Accessibility"); verify(settings.back());tokens.reduceMotion=false }
    function test_lock_preview_signal() { settings.navigate("Lock screen"); settings.lockRequested(); compare(lockSpy.count,1) }
}
}
