// SPDX-License-Identifier: MIT
pragma solidity ^0.8.29;
import {AbstractReactive} from "reactive-lib-omni/src/base/AbstractReactive.sol";
import {ISystemContract} from "reactive-lib-omni/src/interfaces/ISystemContract.sol";

/// @notice Watches standard ERC-20 Transfer events, not ERC-721 transfers.
contract TransferReactor is AbstractReactive {
    uint256 public constant TRANSFER = uint256(keccak256("Transfer(address,address,uint256)"));
    address public immutable owner;
    address public immutable token;
    address public immutable wallet;
    uint256 public immutable originChain;
    uint256 public immutable destinationChain;
    uint256 public immutable minimum;
    bool public immutable incoming;
    address public recipient;
    mapping(bytes32 => bool) public processed;
    event Activated(address indexed target);
    event Requested(bytes32 indexed id, address indexed user, uint256 value);
    constructor(uint256 source, address asset, uint256 destination, address watched, uint256 threshold, bool inbound) payable {
        require(source != 0 && destination != 0 && asset != address(0) && watched != address(0));
        owner=msg.sender; token=asset; wallet=watched; originChain=source;
        destinationChain=destination; minimum=threshold; incoming=inbound;
    }
    function systemAddress() external pure returns(address) { return address(SYSTEM); }
    function activate(address target) external {
        require(msg.sender==owner && recipient==address(0) && target!=address(0));
        recipient=target;
        uint256 watched=uint256(uint160(wallet));
        SYSTEM.subscribe(originChain, token, TRANSFER, incoming ? REACTIVE_IGNORE : watched, incoming ? watched : REACTIVE_IGNORE, REACTIVE_IGNORE);
        emit Activated(target);
    }
    function react(LogRecord calldata l) external override onlySystem {
        require(recipient!=address(0));
        if(l.chainId!=originChain || l.contractAddress!=token || l.topic0!=TRANSFER || l.opCode!=3 || l.data.length!=32) return;
        if(l.topic1>type(uint160).max || l.topic2>type(uint160).max) return;
        if((incoming ? l.topic2 : l.topic1)!=uint256(uint160(wallet))) return;
        uint256 value=abi.decode(l.data,(uint256));
        if(value<minimum) return;
        bytes32 id=keccak256(abi.encode(l.chainId,l.contractAddress,l.txHash,l.logIndex));
        if(processed[id]) return;
        processed[id]=true;
        SYSTEM.requestCallbackV_1_0(ISystemContract.CallbackConfiguration_V_1_0({
            chainId:destinationChain,recipient:recipient,gasLimit:1000000,
            payload:abi.encodeWithSignature("record(address,bytes32,address,uint256)",address(0),id,wallet,value)
        }));
        emit Requested(id,wallet,value);
    }
    function coverDebt() external { require(msg.sender==owner); _coverDebt(); }
}
