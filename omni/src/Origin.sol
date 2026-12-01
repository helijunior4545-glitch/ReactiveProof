// SPDX-License-Identifier: MIT
pragma solidity ^0.8.29;
contract Origin {
    mapping(address => uint256) public nonce;
    event Signal(address indexed user, uint256 indexed sequence, uint256 value);
    function publish(uint256 value) external {
        emit Signal(msg.sender, ++nonce[msg.sender], value);
    }
}
