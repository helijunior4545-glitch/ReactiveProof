// SPDX-License-Identifier: MIT
pragma solidity ^0.8.29;
contract Destination {
    address public immutable proxy;
    address public immutable reactor;
    mapping(bytes32 => bool) public recorded;
    mapping(address => uint256) public latestValue;
    event AlertRecorded(bytes32 indexed id, address indexed user, uint256 value, uint256 timestamp);
    constructor(address callbackProxy, address authorizedReactor) payable {
        require(callbackProxy != address(0) && authorizedReactor != address(0));
        proxy = callbackProxy; reactor = authorizedReactor;
    }
    function record(address sender, bytes32 id, address user, uint256 value) external {
        require(msg.sender == proxy && sender == reactor, "unauthorized callback");
        if (recorded[id]) return;
        recorded[id] = true;
        latestValue[user] = value;
        emit AlertRecorded(id,user,value,block.timestamp);
    }
    function pay(uint256 amount) external {
        require(msg.sender == proxy);
        (bool ok,) = payable(proxy).call{value:amount}(""); require(ok);
    }
    receive() external payable {}
}
