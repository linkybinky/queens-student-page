# Scholarship Shortlist

## Chosen Problem
The chosen problem is the scholarship shortlist. The problem is that each applicants needs to be scored based off of their GPA %, volunteer hours (capped at 200) %, and essay score and then sorted into a list of descending order.

## Chosen Algorithm
The chosen algorithm is merge sort. I chose merge sort because it is a stable and efficient alogrithm. I believe that merge sort is the right algorithm since it is a stable sort. The important of it being a stable sort is that it would allow the scholarship committee to also prioritize early submissions than later submissions. If a soft criteria is speed of submission, then this algorithm would be able to achieve that.

## Demo video/gif/screenshot of test
[https://youtu.be/O5IHmQP763E](https://youtu.be/O5IHmQP763E)

## Problem Breakdown & Computational Thinking
The only precondition is that the data inputted for GPA/Volunteer Hours/Essay score must be an integer/float. Word equivalents of numbers are not accepted (ten must be 10). The app also forces users to give valid inputs, such as no strings in integer/float locations. Unused rows are discarded. Invalid inputs raise an error. 

Decomposition

    - Read and validate data from the input table
    - Compute each applicant's final score
    - Merge sort the applicants (divide and merge)
    - Label the first N applicants as winners
    - Show each step of merge sort

Pattern Recognition

    - Divide loop
    - Merge loop

Abstraction

    Steps to show: 
    
        - One box per applicant with name and final score
        - Groups splitting apart descending a level, then the merging ascending a level
        - Boxes being compared
        - Red arrow indicating where the box jumps
        - A caption showing the steps
        - A hover with GPA/Volunteer/Essay score breakdown
    Steps not shown: 
    
        - Recursion stacks and call frames
        - The sorting and merging process
        - Array copies
        - Python implementation details


Algorithm Design

    - Design input algorithm (table) that validates inputs
    - Design excel paste algorithm that prunes the clipboard data
    - Design the visual sorting algorithm 
    - Design the visual updating system for playing, forward, and backward steps

    Input: 
        - Excel-style array
        - Excel paste
        - # of winners
    Processing: 
        - Validating inputs
        - Computing scores
        - Merge sort
        - Recording sort steps as frames
        - Check if the result is ordered
    Output: 
        - Simulation with an animated sort with a hoverable tooltip. 
        - User can choose to watch the sort or play game that guesses who wins per comparison.
        - User sees how the winners are chosen

Flowchart found in github file named "FlowchartForProject.png"

During the "watch" simulation, the user will see a step by step visual explanation of merge sort. The simulation will have each applicant (element) of the array of applicants be systematically sorted. Hovering over each element will allow the user to see a score breakdown of what their score is comprised of. Moreover, each element is representated by a colour. A white box background indicates that the user is waiting for other users' comparisons to be made (the other side of the merge), blue indicates that the group is currently getting merged or split, the yellow indicates that the two elements are getting compared, the light green indicates that the subarray is currently sorted, the dark green indicates that the element is getting placed into a sorted list. If there is a switch, a red arrow appears indicating the location it is jumping to.

In the "game" simulation, the user will see the same colour indicators as the "watch" simulation, but they will have the option to choose who would win when two elements are getting compared. 

## Steps to Run
Run with gradio to install. Running command used on Render is: python app.py

## Render Link
https://queens-student-page.onrender.com/ (May need moment to start up)'

## Testing Link
[https://youtu.be/Bj-JZQGEl6Y](https://youtu.be/Bj-JZQGEl6Y)

## Author & AI Acknowledgment
AI was used for the development of the code with minimal changes.


