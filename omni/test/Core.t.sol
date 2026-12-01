// SPDX-License-Identifier: MIT
pragma solidity ^0.8.29;
import "../src/Origin.sol";
import "../src/Reactor.sol";
import "../src/Destination.sol";
interface Vm { function prank(address) external; function expectRevert() external; function etch(address,bytes calldata) external; }
contract MockSystem is IOmni {
    uint256 public requests;
    bytes public lastPayload;
    function subscribe(uint256,address,uint256,uint256,uint256 topic2,uint256 topic3) external pure {
        require(topic2 == 0xa65f96fc951c35ead38878e0f0b7a3c744a6f5ccc1476b313353ce31712313ad && topic3 == topic2, "wrong wildcard");
    }
    function requestCallbackV_1_0(CallbackConfiguration_V_1_0 memory config) external { requests++; lastPayload=config.payload; }
}
contract CoreTest {
    Vm constant vm = Vm(address(uint160(uint256(keccak256("hevm cheat code")))));
    Reactor r; Destination d; Origin o;
    address constant PROXY=address(123);
    function setUp() public {
        o=new Origin();
        r=new Reactor(84532,address(o),1301,address(this),100);
        MockSystem mock=new MockSystem();
        vm.etch(r.SYSTEM(),address(mock).code);
        d=new Destination(PROXY,address(r));
        r.activate(address(d));
    }
    function signal(uint256 value) internal view returns (Reactor.LogRecord memory l) {
        l.chain_id=84532; l._contract=address(o); l.topic_0=r.SIGNAL();
        l.topic_1=uint256(uint160(address(this))); l.data=abi.encode(value);
        l.op_code=3; l.tx_hash=1; l.log_index=2;
    }
    function testThresholdAndReplay() public {
        Reactor.LogRecord memory low=signal(99);
        Reactor.LogRecord memory high=signal(100);
        address system=r.SYSTEM();
        vm.prank(system); r.react(low);
        require(MockSystem(system).requests()==0);
        vm.prank(system); r.react(high);
        vm.prank(system); r.react(high);
        require(MockSystem(r.SYSTEM()).requests()==1);
    }
    function testUnauthorizedReaction() public {
        Reactor.LogRecord memory l=signal(100);
        vm.expectRevert(); r.react(l);
    }
    function testCallbackAuthentication() public {
        bytes32 id=bytes32(uint256(1));
        vm.expectRevert(); d.record(address(r),id,address(this),100);
        vm.expectRevert(); vm.prank(PROXY); d.record(address(42),id,address(this),100);
        vm.prank(PROXY); d.record(address(r),id,address(this),100);
        vm.prank(PROXY); d.record(address(r),id,address(this),200);
        require(d.latestValue(address(this))==100 && d.recorded(id));
    }
    function testMalformedSignalIgnored() public {
        Reactor.LogRecord memory l=signal(100);
        l.op_code=2;
        vm.prank(r.SYSTEM()); r.react(l);
        l.op_code=3; l.data=hex"01";
        vm.prank(r.SYSTEM()); r.react(l);
        require(MockSystem(r.SYSTEM()).requests()==0);
    }
    function testOriginSequence() public {
        o.publish(100); o.publish(200); require(o.nonce(address(this))==2);
    }
}
