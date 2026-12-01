// SPDX-License-Identifier: MIT
pragma solidity ^0.8.29;
import {AbstractCallback} from "reactive-lib-omni/src/base/AbstractCallback.sol";
import {IPayable} from "reactive-lib-omni/src/interfaces/IPayable.sol";
contract Destination is AbstractCallback {
    address public immutable proxy;
    address public immutable reactor;
    mapping(bytes32 => bool) public recorded;
    mapping(address => uint256) public latestValue;
    event AlertRecorded(bytes32 indexed id, address indexed user, uint256 value, uint256 timestamp);
    constructor(address callbackProxy, address authorizedReactor) payable AbstractCallback(IPayable(payable(callbackProxy)), authorizedReactor) {
        require(callbackProxy != address(0) && authorizedReactor != address(0));
        proxy = callbackProxy; reactor = authorizedReactor;
    }
    function record(address sender, bytes32 id, address user, uint256 value) external onlyServiceProvider onlyCallbackSender(sender) {
        if (recorded[id]) return;
        recorded[id] = true;
        latestValue[user] = value;
        emit AlertRecorded(id,user,value,block.timestamp);
    }
    function coverDebt() external { _coverDebt(); }
}
