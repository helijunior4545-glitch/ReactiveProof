// SPDX-License-Identifier: MIT
pragma solidity ^0.8.29;
import "../src/TransferReactor.sol";
import "../src/Destination.sol";
import {IReactive} from "reactive-lib-omni/src/interfaces/IReactive.sol";
import {ISystemContract} from "reactive-lib-omni/src/interfaces/ISystemContract.sol";
interface TransferVm { function prank(address) external; function expectRevert() external; function etch(address,bytes calldata) external; }
contract TransferMock {
    uint256 public requests;
    uint256 public fromTopic;
    uint256 public toTopic;
    bytes public payload;
    function subscribe(uint256,address,uint256,uint256 from_,uint256 to_,uint256) external { fromTopic=from_; toTopic=to_; }
    function requestCallbackV_1_0(ISystemContract.CallbackConfiguration_V_1_0 memory c) external { requests++; payload=c.payload; }
}
contract TransferReactorTest {
    TransferVm constant vm=TransferVm(address(uint160(uint256(keccak256("hevm cheat code")))));
    address constant TOKEN=address(0x1234);
    address constant WALLET=address(0x2345);
    address constant OTHER=address(0x3456);
    address constant PROXY=address(0x4567);
    uint256 constant IGNORE=0xa65f96fc951c35ead38878e0f0b7a3c744a6f5ccc1476b313353ce31712313ad;
    TransferReactor r;
    Destination d;
    address system;
    function setUp() public { configure(true); }
    function configure(bool inbound) internal {
        r=new TransferReactor(84532,TOKEN,1301,WALLET,100,inbound);
        system=r.systemAddress();
        TransferMock mock=new TransferMock();
        vm.etch(system,address(mock).code);
        d=new Destination(PROXY,address(r));
        r.activate(address(d));
    }
    function logFor(uint256 value,address from_,address to_) internal view returns(IReactive.LogRecord memory l) {
        l.chainId=84532;l.contractAddress=TOKEN;l.topic0=r.TRANSFER();l.topic1=uint256(uint160(from_));l.topic2=uint256(uint160(to_));
        l.opCode=3;l.data=abi.encode(value);l.txHash=9;l.logIndex=1;
    }
    function deliver(IReactive.LogRecord memory l) internal { vm.prank(system);r.react(l); }
    function testIncomingAndReplay() public {
        require(TransferMock(system).fromTopic()==IGNORE && TransferMock(system).toTopic()==uint256(uint160(WALLET)));
        deliver(logFor(99,OTHER,WALLET));
        deliver(logFor(100,WALLET,OTHER));
        require(TransferMock(system).requests()==0);
        deliver(logFor(100,OTHER,WALLET));
        deliver(logFor(100,OTHER,WALLET));
        require(TransferMock(system).requests()==1);
        bytes32 id=keccak256(abi.encode(uint256(84532),TOKEN,uint256(9),uint256(1)));
        require(keccak256(TransferMock(system).payload())==keccak256(abi.encodeWithSignature("record(address,bytes32,address,uint256)",address(0),id,WALLET,uint256(100))));
        vm.prank(PROXY);d.record(address(r),id,WALLET,100);
        require(d.recorded(id) && d.latestValue(WALLET)==100);
    }
    function testOutgoing() public {
        configure(false);
        require(TransferMock(system).fromTopic()==uint256(uint160(WALLET)) && TransferMock(system).toTopic()==IGNORE);
        deliver(logFor(100,OTHER,WALLET));
        deliver(logFor(100,WALLET,OTHER));
        require(TransferMock(system).requests()==1);
    }
    function testRejectUnrelatedAndMalformedEvents() public {
        IReactive.LogRecord memory l=logFor(100,OTHER,WALLET);
        l.contractAddress=OTHER;deliver(l);
        l.contractAddress=TOKEN;l.chainId=1301;deliver(l);
        l.chainId=84532;l.opCode=4;deliver(l);
        l.opCode=3;l.data=hex"01";deliver(l);
        l.data=abi.encode(uint256(100));l.topic1=type(uint256).max;deliver(l);
        require(TransferMock(system).requests()==0);
    }
    function testOnlySystem() public {
        IReactive.LogRecord memory l=logFor(100,OTHER,WALLET);
        vm.expectRevert();r.react(l);
    }
}
