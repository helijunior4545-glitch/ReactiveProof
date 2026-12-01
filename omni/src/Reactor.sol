// SPDX-License-Identifier: MIT
pragma solidity ^0.8.29;
import {AbstractReactive} from "reactive-lib-omni/src/base/AbstractReactive.sol";
import {ISystemContract} from "reactive-lib-omni/src/interfaces/ISystemContract.sol";
contract Reactor is AbstractReactive {
    function systemAddress() external pure returns(address) { return address(SYSTEM); }
    uint256 public constant SIGNAL = uint256(keccak256("Signal(address,uint256,uint256)"));
    address public immutable owner;
    address public immutable origin;
    uint256 public immutable originChain;
    uint256 public immutable destinationChain;
    uint256 public immutable threshold;
    address public immutable watchedUser;
    address public recipient;
    mapping(bytes32 => bool) public processed;
    event Activated(address indexed target);
    event Requested(bytes32 indexed id, address indexed user, uint256 value);
    constructor(uint256 source, address sourceContract, uint256 destination, address user, uint256 minimum) payable {
        require(source != 0 && destination != 0 && sourceContract != address(0) && user != address(0));
        owner = msg.sender; originChain = source; origin = sourceContract;
        destinationChain = destination; threshold = minimum; watchedUser = user;
    }
    function activate(address target) external {
        require(msg.sender == owner && recipient == address(0) && target != address(0));
        recipient = target;
        emit Activated(target);
        SYSTEM.subscribe(originChain, origin, SIGNAL, uint256(uint160(watchedUser)), REACTIVE_IGNORE, REACTIVE_IGNORE);
    }
    function react(LogRecord calldata log_) external override onlySystem {
        require(recipient != address(0));
        if (log_.chainId != originChain || log_.contractAddress != origin || log_.topic0 != SIGNAL || log_.opCode != 3 || log_.data.length != 32) return;
        if (log_.topic1 != uint256(uint160(watchedUser))) return;
        uint256 value = abi.decode(log_.data, (uint256));
        if (value < threshold) return;
        bytes32 id = keccak256(abi.encode(log_.chainId, log_.contractAddress, log_.txHash, log_.logIndex));
        if (processed[id]) return;
        processed[id] = true;
        SYSTEM.requestCallbackV_1_0(ISystemContract.CallbackConfiguration_V_1_0({
            chainId: destinationChain, recipient: recipient, gasLimit: 1000000,
            payload: abi.encodeWithSignature("record(address,bytes32,address,uint256)", address(0), id, watchedUser, value)
        }));
        emit Requested(id, watchedUser, value);
    }
    function coverDebt() external { require(msg.sender == owner); _coverDebt(); }
}
