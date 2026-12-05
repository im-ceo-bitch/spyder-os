import QtQuick
import QtTest
import "../motion" as Motion

TestCase {
    name: "CoreMotion009"
    when: windowShown
    Motion.MotionDriver { id: driver }
    SignalSpy { id: done; target: driver; signalName: "settled" }
    function init() { driver.snap(0); done.clear() }
    function test_settle() {
        driver.settle(0,1,0,260,340,false)
        tryCompare(driver,"active",false,1500)
        compare(driver.progress,1); compare(done.count,1)
    }
    function test_interrupt() {
        driver.settle(0,1,300,260,340,false)
        tryVerify(function(){return driver.progress>0 && driver.active},1000)
        driver.stop(); var position=driver.progress
        wait(50); compare(driver.progress,position); compare(done.count,0)
        driver.settle(position,0,0,260,300,false)
        tryCompare(driver,"active",false,1500);compare(driver.progress,0);compare(done.count,1)
    }
    function test_reduceMotion() {
        driver.settle(0,1,0,260,340,true)
        tryCompare(driver,"active",false,1000);compare(driver.progress,1)
    }
}
