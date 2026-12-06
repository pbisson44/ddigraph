Feature: Detect and preview a DDI file
  Before loading anything, a user can learn which DDI flavor a file is and
  what graph it makes, with no database and no extra installed.

  Scenario Outline: ddigraph tells each DDI flavor apart
    Given the DDI file "<file>"
    When I detect its flavor
    Then the flavor is "<flavor>"

    Examples:
      | file                  | flavor    |
      | codebook_sample.xml   | codebook  |
      | fragment_instance.xml | lifecycle |
      | cdi_valid_minimal.xml | cdi       |

  Scenario: The preview counts what the parse makes
    Given the DDI file "codebook_sample.xml"
    When I preview it
    Then the preview reports as many nodes as the parse makes
    And the preview lists the node type "Variable" 3 times
