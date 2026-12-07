// SPDX-License-Identifier: MIT
pragma solidity 0.8.39;

contract RepairLedger {
    enum Step { Unregistered, Received, InRepair, ReadyForPickup }

    error OperatorOnly();
    error UnknownDemoCase();
    error StatusChanged(Step current);
    error CaseCompleted();

    address public immutable operator;
    mapping(uint32 => Step) private steps;

    event StatusChangedOnChain(
        uint32 indexed caseNumber,
        Step previous,
        Step current,
        address indexed recordedBy
    );

    constructor() {
        operator = msg.sender;
    }

    function status(uint32 caseNumber) external view returns (Step) {
        validateDemoCase(caseNumber);
        return steps[caseNumber];
    }

    function advance(uint32 caseNumber, Step expected) external {
        if (msg.sender != operator) revert OperatorOnly();
        validateDemoCase(caseNumber);
        Step current = steps[caseNumber];
        if (current != expected) revert StatusChanged(current);
        if (current == Step.ReadyForPickup) revert CaseCompleted();
        Step next = Step(uint8(current) + 1);
        steps[caseNumber] = next;
        emit StatusChangedOnChain(caseNumber, current, next, msg.sender);
    }

    function validateDemoCase(uint32 caseNumber) private pure {
        if (caseNumber < 1001 || caseNumber > 1003) revert UnknownDemoCase();
    }
}
